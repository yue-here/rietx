"""The TOPAS ``.inp`` project reader.

Every fixture here is written inline, per ``io/CLAUDE.md``: a text format's
lines are self-describing, so a literal in the test says more than a writer
that shares constants with the parser could.

The site-line forms are not invented. Each one below was taken from a real file
in a 606-``.inp`` archive, and the comment on each says what reading it wrong
cost — because the failure mode this reader exists to prevent is not a crash but
a *wrong number with nothing raised*. Two of them were measured: a phase
fraction read as 0.596 wt% when the file said 11.596, and one read as 0.931 when
the file said 60.931.
"""

import math
import re
from pathlib import Path

import numpy as np
import pytest

import rietx as rx
from rietx.crystallography.symmetry import get_spacegroup
from rietx.io.projects import coverage, topas
from rietx.io.projects.topas import (
    _CELL_MACROS,
    TopasInpError,
    _cell_search_text,
    _masked,
    from_structure,
    normalize_space_group,
    normalize_species,
    read_topas_inp,
    refined,
    resolve_ifdefs,
    strip_comments,
    symbol_table,
    to_structure,
    topas_species,
    write_topas_inp,
)
from rietx.schemas.structure import MagneticParent


def _inp(directory: Path, name: str, text: str) -> Path:
    """Write a fixture .inp. One writer, so the encoding is named once."""
    path = directory / name
    path.write_text(text, encoding="utf-8")
    return path


# ----------------------------------------------------------------- rule 1, 2


def test_dead_text_outnumbers_live_text():
    """A wavelength read without stripping comments picks the disabled block.

    Real files carry several instrument blocks and disable all but one, so this
    is the difference between the refinement's own λ and a leftover.
    """
    text = strip_comments("""
        /* la 1 lo 0.7093 */
        ' la 1 lo 1.78897
        la 1 lo 0.41368
    """)
    assert "0.41368" in text
    assert "0.7093" not in text
    assert "1.78897" not in text


def test_ifdef_gates_content():
    live = resolve_ifdefs("#define A\n#ifdef A\nkeep\n#else\ndrop\n#endif\n"
                          "#ifdef B\ndrop2\n#else\nkeep2\n#endif")
    assert "keep" in live and "keep2" in live
    assert "drop" not in live and "drop2" not in live


def test_define_after_use_is_still_defined():
    """TOPAS permits it, so symbols are collected before the walk."""
    assert "keep" in resolve_ifdefs("#ifdef LATER\nkeep\n#endif\n#define LATER")


# -------------------------------------------------------------------- rule 4


@pytest.mark.parametrize("written, iucr", [
    ("Cu+1", "Cu1+"),   # TOPAS's sign-first spelling
    ("O-2", "O2-"),
    ("Y+3", "Y3+"),
    ("Cu1+", "Cu1+"),   # already IUCr order, left alone
    ("Co", "Co"),
    ("7Li+1", "7Li1+"),  # an isotope ion: the mass number stays in front
    ("60Ni", "60Ni"),
])
def test_species_are_normalised_to_iucr_order(written, iucr):
    assert normalize_species(written) == iucr


@pytest.mark.parametrize("iucr, written", [
    ("Zr4+", "Zr+4"),   # TOPAS stops on `occ Zr4+` ("Cannot find zr4 in file isotopes.txt")
    ("O2-", "O-2"),
    ("Cu1+", "Cu+1"),
    ("Cu+1", "Cu+1"),   # already TOPAS's order, left alone
    ("Mn", "Mn"),
    ("Wat", "Wat"),     # not an element plus a charge: written as it is
    ("7Li1+", "7Li+1"),  # TOPAS stops on `occ 7Li1+` ("Cannot find 7li1 in file isotopes.txt")
    ("60Ni2+", "60Ni+2"),
    ("7Li", "7Li"),     # an isotope is mass-number-first in TOPAS too
    ("D", "D"),
])
def test_species_are_written_in_topas_order(iucr, written):
    """Issue #550: the inverse of rule 4, and a round trip through it."""
    assert topas_species(iucr) == written
    assert normalize_species(topas_species(iucr)) == normalize_species(iucr)


@pytest.mark.parametrize("species, written", [
    ("Cu+", "Cu+1"),     # rietx computes the tabulated Cu1+ (WP-1527)
    ("Na+", "Na+1"),
    ("Cl-", "Cl-1"),
    ("7Li+", "7Li+1"),   # the mass number stays
    ("Fe+", "Fe"),       # no Fe1+ in rietx's table: it computes neutral Fe
    ("57Fe+", "57Fe"),
])
def test_a_species_is_written_as_the_atom_rietx_computes(species, written):
    """The maintainer's rule (WP-1527, 2026-10-03): no species is refused, and
    none is written as an atom rietx did not compute. TOPAS reads `Cu+1` as
    the ion; it has no `Cu+` at all."""
    assert topas_species(species) == written


def test_a_written_ion_reads_back_and_a_substitution_is_named(tmp_path):
    """`Cu+` round-trips as Cu¹⁺. `Fe+` is written as the neutral Fe rietx
    computed, and the writer names that label and only that one."""
    def site(label, species, xyz):
        return rx.Atom(label=label, species=species,
                       x=rx.Parameter(value=xyz), y=rx.Parameter(value=xyz),
                       z=rx.Parameter(value=xyz),
                       biso=rx.Parameter(value=0.5, min=0.0, max=25.0))
    structure = rx.Structure(phases=[rx.Phase(
        name="syn", space_group="Pm-3m", cell=rx.Cell.cubic(4.0),
        atoms=[site("A1", "Cu+", 0.0), site("A2", "Fe+", 0.5)])])
    diags: list = []
    write_topas_inp(structure, tmp_path / "syn.inp", diagnostics=diags)
    back = to_structure(read_topas_inp(tmp_path / "syn.inp"))
    assert [a.species for a in back.phases[0].atoms] == ["Cu1+", "Fe"]
    [named] = [d for d in diags if d.code == "TOPAS_SPECIES_WRITTEN_NEUTRAL"]
    assert named.where == ["phases.0.atoms.A2.species"]
    assert "'Fe+'" in named.message and "neutral Fe" in named.message


@pytest.mark.parametrize("written, expected", [
    ("Pn-3mZ", "Pn-3m:2"),   # Z = Zentrum = origin choice 2
    ("P63mcZ", "P63mc:2"),
    ("R-3cH", "R-3c:H"),
    ("R-3cR", "R-3c:R"),
    ("Fm-3m", "Fm-3m"),      # a final letter that is part of the symbol
    ("Pnma", "Pnma"),
    ("P1", "P1"),
])
def test_origin_and_axis_suffixes_are_translated_not_dropped(written, expected):
    """Dropping the letter selects the *other* origin with nothing raised —
    for #224 a bare ``Pn-3m`` is choice 1, and Cu2O is conventionally choice 2.
    """
    assert normalize_space_group(written) == expected


# ----------------------------------------- the repairs are visible on a channel

def test_diagnostics_surface_the_species_and_origin_repairs(tmp_path):
    """Both repairs reach `model.phases` but a caller reading it back cannot tell
    them from a stated value, so `read_topas_inp(diagnostics=[])` records them —
    the same channel `structure_from_cif` and `read_pattern` take. One diagnostic
    per distinct rewrite (two `La+3` sites → one, carrying both atom paths), not
    one per atom."""
    inp = _inp(tmp_path, "cu2o.inp",
               'str\nphase_name "cu2o"\nspace_group "Pn-3mZ"\nCubic_(lpa 4.27)\n'
               'site La1 x 0 y 0 z 0 occ La+3 1. beq !b 0.5\n'
               'site La2 x 0.5 y 0.5 z 0.5 occ La+3 1. beq !b 0.5\n'
               'site Cu1 x 0.25 y 0.25 z 0.25 occ Cu+1 1. beq !c 0.5\n')
    diags = []
    model = read_topas_inp(inp, diagnostics=diags)

    origin = [d for d in diags if d.code == "TOPAS_ORIGIN_TRANSLATED"]
    codes = sorted(d.code for d in diags)
    # La+3 (two sites, deduped) and Cu+1 (one) → two species diagnostics + one origin
    assert codes == ["TOPAS_ORIGIN_TRANSLATED",
                     "TOPAS_SPECIES_NORMALISED", "TOPAS_SPECIES_NORMALISED"]
    by_raw = {("La3+" in d.message): d for d in diags
              if d.code == "TOPAS_SPECIES_NORMALISED"}
    la = by_raw[True]
    assert "La+3" in la.message and "La3+" in la.message
    assert la.where == ["phases.0.atoms.La1.species", "phases.0.atoms.La2.species"]
    assert origin[0].where == ["phases.cu2o.space_group"]
    assert "Pn-3mZ" in origin[0].message and "Pn-3m:2" in origin[0].message
    assert all(d.level == "info" for d in diags)
    # the model carries the repaired values regardless
    assert model.phases[0].space_group == "Pn-3m:2"
    assert [s.species for s in model.phases[0].sites] == ["La3+", "La3+", "Cu1+"]


def test_the_repairs_are_made_with_or_without_the_channel(tmp_path):
    """`diagnostics` makes the repairs *visible*, it does not change what is
    built: the model is identical whether or not a list is passed, and a file
    that needs no repair leaves an empty list."""
    inp = _inp(tmp_path, "cu2o.inp",
               'str\nphase_name "cu2o"\nspace_group "Pn-3mZ"\nCubic_(lpa 4.27)\n'
               'site Cu1 x 0.25 y 0.25 z 0.25 occ Cu+1 1. beq !c 0.5\n')
    with_channel = read_topas_inp(inp, diagnostics=[])
    without = read_topas_inp(inp)
    assert with_channel.phases[0].space_group == without.phases[0].space_group
    assert ([s.species for s in with_channel.phases[0].sites]
            == [s.species for s in without.phases[0].sites])

    clean = _inp(tmp_path, "clean.inp",
                 'str\nphase_name "P"\nspace_group "Pm-3m"\nCubic_(lpa 4.16)\n'
                 'site A1 x 0 y 0 z 0 occ La 1. beq !b 0.5\n')
    diags = []
    read_topas_inp(clean, diagnostics=diags)
    assert diags == []


def test_the_skipped_block_reports_through_the_channel_but_still_refuses_at_build(tmp_path):
    """The report arm of "report or refuse, never drop": a `str` block stating a
    cell and a site but no `phase_name`/`space_group` is recorded on
    `model.skipped_blocks` whether or not a list is passed, and reports one
    `TOPAS_BLOCK_SKIPPED` when one is. Reporting it does not turn it into a silent
    drop — building a `Structure` while a named phase also builds still refuses,
    because dropping the cell-bearing block would unbalance the weight fractions,
    and that refusal must hold whether or not a caller passed a list."""
    inp = _inp(tmp_path, "nameless.inp",
               'str\nphase_name "P"\nspace_group "Pm-3m"\nCubic_(lpa 4.16)\n'
               'site A1 x 0 y 0 z 0 occ La 1. beq !b 0.5\n'
               'str\na 4.0\nb 4.0\nc 4.0\n'
               'site B1 x 0 y 0 z 0 occ La 1. beq !b 0.5\n')
    diags = []
    model = read_topas_inp(inp, diagnostics=diags)

    skipped = [d for d in diags if d.code == "TOPAS_BLOCK_SKIPPED"]
    assert len(skipped) == 1
    assert skipped[0].level == "warning"
    assert skipped[0].where == ["skipped_blocks.0"]
    assert "no phase_name" in skipped[0].message
    assert "site line" in skipped[0].message
    assert "a cell" in skipped[0].message

    # Recorded whether or not a list is passed — the read never drops it silently.
    assert len(model.skipped_blocks) == 1
    assert len(read_topas_inp(inp).skipped_blocks) == 1
    assert [p.name for p in model.phases] == ["P"]

    # Report at read; refuse at build; drop never.
    with pytest.raises(TopasInpError, match="weight fractions"):
        to_structure(model)
    # ... and the refusal says which lines would let it build instead
    with pytest.raises(TopasInpError,
                       match='add a `phase_name "…"` line and a `space_group "…"` line to it'):
        to_structure(model)


@pytest.mark.parametrize("block, wanted, unwanted", [
    # a magnetic `str` the way TOPAS's own examples write one: the
    # `mag_space_group` stands in for the `space_group`, so only the name is
    # missing, and the remedy must not ask for a `space_group` it has
    ('str\nmag_space_group 62.448\na 5.5\nb 7.7\nc 5.5\n'
     'site Mn1 x 0 y 0 z 0.5 occ Mn+3 1 beq 0.5\n',
     ['add a phase_name "…" line to it'], ['space_group "…" line']),
    # nothing to name it by and no group: both lines are asked for
    ('str\na 4.0\nb 4.0\nc 4.0\nsite B1 x 0 y 0 z 0 occ La 1. beq !b 0.5\n',
     ['phase_name "…" line and a space_group "…" line'], []),
])
def test_a_skipped_block_says_which_line_would_make_it_a_phase(
        tmp_path, block, wanted, unwanted):
    """The skipped block's report and the build's refusal both said what the
    block *lacked* and never that one line would make it readable — so a
    nameless magnetic `str`, the only block in its file, ended in "no phase
    carries a cell" about a block carrying one. The remedy is named on the
    diagnostic's ``suggestion`` and on the refusal, and it asks only for what
    is missing."""
    inp = _inp(tmp_path, "nameless.inp", block)
    diags = []
    model = read_topas_inp(inp, diagnostics=diags)
    (skipped,) = [d for d in diags if d.code == "TOPAS_BLOCK_SKIPPED"]
    with pytest.raises(TopasInpError) as exc:
        to_structure(model)
    suggestion = (skipped.suggestion.replace("Add ", "add ")
                  .replace("to the block", "to it"))
    for said in (suggestion, str(exc.value)):
        said = said.replace("`", "")
        assert all(w in said for w in wanted), said
        assert not any(u in said for u in unwanted), said


# -------------------------------------------------------------------- rule 3

#: One site line per real spelling found in the archive, with the value the
#: file states. The parametrisation is the point: a parser that handles four of
#: these and drops the fifth produces a structure that is wrong in one atom,
#: which is a wrong structure factor and a *better* Rwp than the right model.
SITE_LINES = [
    # plain literals
    ("site A1 x 0 y 0 z 0 occ Na+1 1 beq b 0.5", (0.0, 0.0, 0.0), 1.0, 0.5),
    # equation for a special position
    ("site A1 x = 1/3; y = 2/3; z 0.25 occ Na+1 1 beq b 0.5",
     (1 / 3, 2 / 3, 0.25), 1.0, 0.5),
    # a *named* refined value, backtick marker
    ("site A1 x nx 0.4938` y ny 0.24625` z nz 0.25` occ Na+1 1 beq b 0.8`",
     (0.4938, 0.24625, 0.25), 1.0, 0.8),
    # `!` fix flag BEFORE the name, and an `_esd` suffix on the number
    ("site A1 x 0 y 0 z !ph1_cr1_z 0.33489_0.00003 occ Cr+3 1. beq !bcr 1",
     (0.0, 0.0, 0.33489), 1.0, 1.0),
    # `@,` — a refined value TOPAS did not name
    ("site A1 x @, 0.19776` y 0.5 z 0.5 occ B 1. beq @, 0.5884`",
     (0.19776, 0.5, 0.5), 1.0, 0.5884),
    # name then equation
    ("site A1 x Zr1_x =1/2; y Zr1_y =1/2; z Zr1_z =1/3; occ Zr 1.0 beq 1",
     (0.5, 0.5, 1 / 3), 1.0, 1.0),
    # the A1/A2/A3 coordinate macro, flag inside the parenthesis
    ("site A1 A1(!xO3, 0.00143 , 0.00143) A2(!yO3, 0.03550 , 0.03550) "
     "A3(!zO3, 0.21526 , 0.21526) occ O 1.0 beq !bval 0",
     (0.00143, 0.03550, 0.21526), 1.0, 0.0),
    # occupancy OMITTED — TOPAS defaults to full, and reading the token after
    # the species as a number picked up the word "beq" and raised ValueError
    ("site A1 x 0.5 y 0. z 0.5 occ Sr+2 beq 0.7650`",
     (0.5, 0.0, 0.5), 1.0, 0.7650),
    # a partial occupancy with a flag and a name, carrying `vcocc`
    ("site A1 x 0.5 y 0.5 z 0.5 occ Na+1 !occ_A1 0.5 vcocc beq bval1 1.5",
     (0.5, 0.5, 0.5), 0.5, 1.5),
]


@pytest.mark.parametrize("line, xyz, occ, beq", SITE_LINES)
def test_every_real_site_spelling_reads(tmp_path, line, xyz, occ, beq):
    inp = _inp(tmp_path, "s.inp", f'str\nphase_name "P"\nspace_group "P1"\na 5.0\n{line}\n')
    (site,) = read_topas_inp(inp).phases[0].sites
    assert (site.x, site.y, site.z) == pytest.approx(xyz)
    assert site.occupancy == pytest.approx(occ)
    assert site.beq == pytest.approx(beq)


def test_an_equation_referencing_another_parameter_resolves(tmp_path):
    """``y = ph1_O1_x;`` is how a tetragonal oxygen says y is tied to x.

    Refusing it cost 14 archive files, the tier-1 references among them.
    """
    inp = _inp(tmp_path, "s.inp", 'str\nphase_name "Trirutile"\nspace_group "P42/mnm"\na 4.58\n'
                   'site O1 x ph1_O1_x 0.29935` y = ph1_O1_x; z 0 occ O-2 1. '
                   'beq ph1_beq_o1 0.34174`\n')
    (site,) = read_topas_inp(inp).phases[0].sites
    assert site.x == pytest.approx(0.29935)
    assert site.y == pytest.approx(0.29935)


def test_the_written_value_stands_where_the_equation_does_not_resolve(tmp_path):
    """``= expr;: value`` — the number after ``;:`` is what TOPAS last wrote.

    It stands where this reader cannot evaluate the equation, which is what
    made the WISH parametric files readable.
    """
    inp = _inp(tmp_path, "s.inp", 'prm Fe1_x = 1/4 + Fe1_dx;:  0.25733\n'
                   'str\nphase_name "P"\nspace_group "P1"\na 5.0\n'
                   'scale =scph1*scb1;:  0.0844868572`\n'
                   'site Fe1 x = Fe1_x; y 0 z 0 occ Fe 1 beq b 0.5\n')
    model = read_topas_inp(inp)
    assert model.phases[0].scale == pytest.approx(0.0844868572)
    assert model.phases[0].sites[0].x == pytest.approx(0.25733)


def test_symbol_table_binds_the_evaluated_value(tmp_path):
    assert symbol_table("prm Fe1_x = 1/4 + Fe1_dx;:  0.25733")["Fe1_x"] == \
        pytest.approx(0.25733)


def test_an_unresolvable_coordinate_raises_naming_file_phase_and_line(tmp_path):
    """A dropped site is a wrong structure factor, so this is a hard error.

    The measured cost of the alternative: an earlier parser demanded a bare
    number, silently dropped Y1 and Ba1 from YBaCo4O7 (5 of 7 sites) and
    produced a 98 wt% phase-fraction error with a *better* Rwp than the correct
    model — 0.02370 against 0.02353.
    """
    inp = _inp(tmp_path, "broken.inp", 'str\nphase_name "Unreadable"\nspace_group "P1"\na 5.0\n'
                   'site A1 x 0 y 0 z = 1-nothing_defined; occ Na+1 1 beq b 0.5\n')
    with pytest.raises(TopasInpError) as exc:
        read_topas_inp(inp)
    assert "broken.inp" in str(exc.value)
    assert "Unreadable" in str(exc.value)
    assert "cannot read z" in str(exc.value)


def test_a_token_with_no_number_never_escapes_as_a_bare_valueerror(tmp_path):
    """Root CLAUDE.md: a reader raises naming the file, never its parser's
    exception. Three archive files reached ``ValueError('beq')`` this way."""
    inp = _inp(tmp_path, "s.inp", 'str\nphase_name "P"\nspace_group "P1"\na 5.0\n'
                   'site A1 x 0 y 0 z 0 occ Na+1 !occ_A1 beq b 0.5\n')
    model = read_topas_inp(inp)          # must not raise ValueError
    assert model.phases[0].sites[0].occupancy == pytest.approx(1.0)


# ------------------------------------------------ the nameless-value bug class


@pytest.mark.parametrize("line, expected", [
    # both nameless forms are real lines from one PbPdO2 file, and both were
    # read with their integer part eaten: 0.596 and 0.931
    ("weight_percent  11.596`", 11.596),
    ("weight_percent  60.931`", 60.931),
    ("weight_percent perc_PbPdO2  17.407`", 17.407),
    ("weight_percent !ph3_wtpct  100.000`", 100.0),
    ("weight_percent @  31.610`", 31.610),
    ("weight_percent cBN_wtpct  0.000`", 0.0),   # a phase refined to absent
])
def test_a_nameless_value_keeps_its_integer_part(tmp_path, line, expected):
    """``(?:\\w+\\s+)?`` in front of a value eats digits, because ``\\w``
    matches one. That is how ``weight_percent 97.9`` came back 0.9."""
    inp = _inp(tmp_path, "s.inp", f'str\nphase_name "P"\nspace_group "P1"\na 5.0\n{line}\n')
    assert read_topas_inp(inp).phases[0].weight_percent == pytest.approx(expected)


@pytest.mark.parametrize("line, expected", [
    ("scale @, 0.00135564312`", 0.00135564312),
    ("scale !cBN_scale  1e-15", 1e-15),
    ("scale ph2_scale  5.17632205e-006_3.88e-006_LIMIT_MIN_1e-015", 5.17632205e-06),
    ("scale ph1_scale  8.3652308e-006", 8.3652308e-06),
])
def test_scale_is_read_not_silently_defaulted(tmp_path, line, expected):
    """A scale read as absent is replaced by ``to_structure``'s 1e-4 default,
    which is a made-up number standing where the file had a measured one."""
    inp = _inp(tmp_path, "s.inp", f'str\nphase_name "P"\nspace_group "P1"\na 5.0\n{line}\n')
    assert read_topas_inp(inp).phases[0].scale == pytest.approx(expected)


@pytest.mark.parametrize("power", ["9**9**9", "9^9^9"])
def test_arithmetic_is_not_eval(tmp_path, power):
    """A malformed file cannot put an unbounded computation inside a reader:
    ``**`` is no TOPAS operator, and ``^`` overflows in floats."""
    inp = _inp(tmp_path, "s.inp", 'str\nphase_name "P"\nspace_group "P1"\na 5.0\n'
                   f'site A1 x = {power}; y 0 z 0 occ Na+1 1 beq b 0.5\n')
    with pytest.raises(TopasInpError):
        read_topas_inp(inp)


# ------------------------------------------------------------------- the model


def test_cell_limits_are_read_and_a_contradicting_one_is_dropped(tmp_path):
    """The file's own ``min``/``max`` are part of the author's model — a phase
    the data cannot see is a flat direction without them. But TOPAS writes the
    converged value back, so value and bound can end up on opposite sides, and
    handing pydantic both raised a validation error out of a reader.
    """
    inp = _inp(tmp_path, "s.inp", 'str\nphase_name "P"\nspace_group "P1"\n'
                   'a lpa 6.2977` min 6.26 max 6.29\nc lpc 10.2458`\n'
                   'site A1 x 0 y 0 z 0 occ Na+1 1 beq b 0.5\n')
    phase = read_topas_inp(inp).phases[0]
    assert phase.cell_limits["a"] == (6.26, 6.29)
    cell = to_structure(read_topas_inp(inp)).phases[0].cell
    assert cell.a.value == pytest.approx(6.2977)
    assert cell.a.min == pytest.approx(6.26)     # the bound that holds is kept
    assert cell.a.max == float("inf")            # the one it contradicts is not


def test_a_disabled_phase_is_not_in_the_model(tmp_path):
    inp = _inp(tmp_path, "s.inp", '#ifdef NEVER\nstr\nphase_name "ghost"\nspace_group "P1"\n'
                   'a 99.0\n#endif\n'
                   'str\nphase_name "real"\nspace_group "P1"\na 5.0\n'
                   'site A1 x 0 y 0 z 0 occ Na+1 1 beq b 0.5\n')
    assert [p.name for p in read_topas_inp(inp).phases] == ["real"]


def test_the_emission_macro_is_reported_never_expanded(tmp_path):
    """ATTRIBUTION.md's fence: TOPAS is closed, so its macro library is not
    reproduced. Only the anode is reported; wavelengths come from rietx's own
    table."""
    inp = _inp(tmp_path, "s.inp", "CuKa5(0.0001)\nRadius(217.5)\n")
    model = read_topas_inp(inp)
    assert (model.anode, model.emission_macro) == ("CuKa", "CuKa5")
    assert model.wavelength is None
    assert model.goniometer_radius_mm == pytest.approx(217.5)


def test_to_structure_builds_a_refinable_structure(tmp_path):
    """``beq`` is TOPAS's B and ``biso`` is also B — no 8π² conversion."""
    inp = _inp(tmp_path, "s.inp", 'str\nphase_name "LaB6"\nspace_group "Pm-3m"\n'
                   'Cubic_(lpa 4.15689)\nscale ph_scale 0.000225160497\n'
                   'site La1 x 0 y 0 z 0 occ La 1. beq !bla 0.4389\n'
                   'site B1 x !bx 0.19895 y 0.5 z 0.5 occ B 1. beq !bb 0.3076\n')
    (phase,) = to_structure(read_topas_inp(inp)).phases
    assert phase.space_group == "Pm-3m"
    assert phase.cell.a.value == pytest.approx(4.15689)
    assert phase.cell.b.value == pytest.approx(4.15689)   # Cubic_ fills b and c
    assert [a.species for a in phase.atoms] == ["La", "B"]
    assert phase.atoms[1].x.value == pytest.approx(0.19895)
    assert phase.atoms[0].biso.value == pytest.approx(0.4389)
    assert phase.scale.value == pytest.approx(0.000225160497)


def test_the_converged_figures_of_merit_are_recovered(tmp_path):
    """The reason the format is worth reading: it carries a *validated* answer.

    The numbers are the NIST SRM 660b LaB6 + cBN reference refinement
    (APS 11-BM run 3095), whose certified cell is 4.15689 Å.
    """
    inp = _inp(tmp_path, "s.inp", 'r_wp 8.04733245 gof 1.52039055\n'
                   'str\nphase_name "LaB6"\nspace_group "Pm-3m"\n'
                   'Cubic_(lpa 4.15689)\nweight_percent ph_lab6_wtpct 17.907\n'
                   'site La1 x 0 y 0 z 0 occ La 1. beq !bla 0.4389\n'
                   'str\nphase_name "cubic_BN"\nspace_group "F-43m"\n'
                   'Cubic_(cbn 3.616466)\nweight_percent cBN_wtpct 82.093\n'
                   'site N1 x 0 y 0 z 0 occ N 1. beq !bn 0.30441\n')
    model = read_topas_inp(inp)
    assert model.r_wp == pytest.approx(8.04733245)
    assert model.gof == pytest.approx(1.52039055)
    assert [p.weight_percent for p in model.phases] == pytest.approx([17.907, 82.093])
    assert model.phases[0].cell["a"] == pytest.approx(4.15689)


def test_a_missing_file_raises_naming_it(tmp_path):
    with pytest.raises(TopasInpError, match="absent.inp"):
        read_topas_inp(tmp_path / "absent.inp")


# ------------------------------------------------- the refine flags (WP-1118)

@pytest.mark.parametrize("line, expected", [
    ("a lp 4.15689`", True),      # backtick: TOPAS wrote it back after refining
    ("a @ 4.15689", True),        # explicitly refined
    ("a @, 4.15689", True),
    ("a !lp 4.15689", False),     # explicitly held
    ("a !lp 4.15689`", False),    # `!` outranks the backtick
    ("a 4.15689", None),          # the file says nothing either way
])
def test_the_refine_flag_is_read_as_a_tri_state(tmp_path, line, expected):
    """A control file's refine flags are the payload, not its numbers.

    They are the part a person cannot reconstruct from a CIF plus a pattern,
    and the part that decides whether a cross-code comparison means anything.
    ``None`` is a third state on purpose: a file that says nothing is not a
    file that said "held", and collapsing the two is what would let a reader
    hand back a confident wrong protocol.
    """
    inp = _inp(tmp_path, "s.inp", f'str\nphase_name "P"\nspace_group "P1"\n{line}\n'
               'site A1 x 0 y 0 z 0 occ Na+1 1 beq b 0.5\n')
    assert read_topas_inp(inp).phases[0].vary.get("a") == expected


def test_a_site_carries_its_own_flags():
    """One site, mixed: a refined coordinate, a held B, an untouched occupancy."""
    line = "site B1 x @, 0.19776` y 0.5 z 0.5 occ B 1. beq !bb 0.3076"
    assert refined("x", line) is True
    assert refined("beq", line) is False
    assert refined("y", line) is None


def test_the_certified_standards_protocol_survives_the_round_trip(tmp_path):
    """The NIST SRM 660b protocol: the certified cell is **held**, and that is
    the fact a transcription loses.

    This is the whole argument for reading the flags. Both phases' scales were
    refined and cBN's cell was refined; LaB6's was not, because 4.15689 Å is
    the certificate's number and holding it is what decorrelates zero and
    displacement from the cell. A reader that returned only the values would
    hand back a model that looks identical and refines to a different answer.
    """
    inp = _inp(tmp_path, "srm660b.inp",
               'r_wp 8.04733245 gof 1.52039055\n'
               'str\nphase_name "LaB6"\nspace_group "Pm-3m"\n'
               'scale ph1_scale  0.000225160497`\na 4.15689\n'
               'site La1 x 0 y 0 z 0 occ La 1. beq !bla 0.4389\n'
               'site B1  x @, 0.19895` y 0.5 z 0.5 occ B 1. beq @, 0.3076`\n'
               'str\nphase_name "cubic_BN"\nspace_group "F-43m"\n'
               'scale ph2_scale  0.00321777397`\na lp_bn  3.616466`\n'
               'site N1 x 0 y 0 z 0 occ N 1. beq @, 0.30441`\n')
    lab6, cbn = to_structure(read_topas_inp(inp)).phases

    assert lab6.cell.a.value == pytest.approx(4.15689)
    # WP-2341 B2: the reader carries the file's flag again
    assert lab6.cell.a.vary is None           # certified, held
    # WP-2341 B2: the reader carries the file's flag again
    assert cbn.cell.a.vary is None            # the internal standard, refined
    # WP-2341 B2: the reader carries the file's flag again
    assert lab6.scale.vary is None and cbn.scale.vary is None
    # WP-2341 B2: the reader carries the file's flag again
    assert lab6.atoms[0].biso.vary is None    # `!bla`
    # WP-2341 B2: the reader carries the file's flag again
    assert lab6.atoms[1].x.vary is None       # `@, 0.19895``


# ------------------------------------------- report or refuse, never drop

def test_mag_space_group_is_not_read_as_the_nuclear_one(tmp_path):
    """`mag_space_group` must not reach `space_group`, and the pin outlives the
    refusal that used to hide the question.

    Found by compiling every structure the reader returns: `mag_space_group
    62.448` matched an unanchored `space_group` and arrived as the *symbol*
    "62.448", which gemmi then refused a long way from the cause. Until
    WP-1328 a read-time raise on `mag_space_group` masked that — the keyword
    could not reach a built phase at all. Now the magnetic construct is read
    (WP-1327 gave the package a magnetic model, and `coverage`'s
    `magnetic space group` row is the declared stance), so the collision is a
    live question again and this is the only thing asserting the answer: `\\b`
    is what keeps the two apart, since `mag_space_group` offers no word
    boundary before `space`.
    """
    inp = _inp(tmp_path, "mag.inp",
               'str\nphase_name "LaMnO3_mag"\nspace_group "P n m a"\n'
               'mag_space_group 62.448\na 5.7 b 7.6 c 5.5\n'
               'site Mn1 x 0 y 0 z 0 occ Mn+3 1 beq b 0.5 mlx 3.4\n')
    model = read_topas_inp(inp)
    (phase,) = model.phases
    assert phase.space_group == "P n m a"
    assert phase.mag_space_group == "62.448"
    assert phase.sites[0].moment == {"mlx": 3.4}
    # ... and the keyword is *read* (a number is the group), so nothing about
    # it is left to report.
    assert not model.coverage.reported
    assert coverage.stance("mag_space_group") is coverage.Stance.READ


def test_a_magnetic_phase_takes_its_bns_number_and_refuses_a_bare_symbol(
        tmp_path):
    """A `mag_space_group` number is the group; a symbol still is not.

    Reading a magnetic `.inp` does not raise — the moments are on the model —
    and a BNS number resolves on its own (spglib, the standard setting), so
    `to_structure` builds with no caller spec and says where the group came
    from. A Shubnikov *symbol* gives no operator list, so the refusal stays at
    `to_structure`, naming the phase, the sites and the symbol.
    """
    text = ('str\nphase_name "LaMnO3_mag"\nspace_group "P n m a"\n'
            'mag_space_group 62.448\na 5.7 b 7.6 c 5.5\n'
            'site Mn1 x 0 y 0 z 0 occ Mn+3 1 beq b 0.5 mlx 0.6\n')
    built_diags: list = []
    built = to_structure(read_topas_inp(_inp(tmp_path, "mag.inp", text)),
                         diagnostics=built_diags)
    assert built.phases[0].magnetic_symmetry.bns_number == "62.448"
    assert built.phases[0].space_group == "P n m a"
    # mlx is fractional: 0.6 of a 5.7 Å edge is 3.42 mu_B along a
    assert built.phases[0].atoms[0].moment.values() == pytest.approx(
        (0.6 * 5.7, 0.0, 0.0))
    (read,) = [d for d in built_diags if d.code == "TOPAS_MAGNETIC_GROUP_READ"]
    assert "'62.448'" in read.message
    assert read.where == ["phases.0.magnetic_symmetry"]

    symbol = read_topas_inp(_inp(tmp_path, "sym.inp", text.replace(
        "mag_space_group 62.448", "mag_space_group \"P n' m a'\"")))
    with pytest.raises(TopasInpError, match="Shubnikov") as excinfo:
        to_structure(symbol)
    assert "P n' m a'" in str(excinfo.value)
    assert "'Mn1'" in str(excinfo.value)
    built = to_structure(symbol, magnetic_symmetry="62.448")
    assert built.phases[0].magnetic_symmetry.bns_number == "62.448"


def test_an_inp_with_no_structural_phase_refuses_naming_the_file(tmp_path):
    """A Pawley or indexing-only `.inp` legitimately has no cell to build from.

    It must still not reach the caller as a pydantic `ValidationError`: a
    reader raises naming the file, and pydantic's report names a field.
    """
    inp = _inp(tmp_path, "pawley.inp", 'r_wp 3.2\nxdd "sample.xy"\n')
    model = read_topas_inp(inp)
    assert model.phases == []
    with pytest.raises(TopasInpError, match="pawley.inp"):
        to_structure(model)


def test_a_phase_whose_sites_were_all_disabled_refuses_naming_the_phase(tmp_path):
    inp = _inp(tmp_path, "gated.inp",
               'str\nphase_name "p21n"\nspace_group "P21/n"\na 5.0\n'
               '#ifdef NEVER\nsite A1 x 0 y 0 z 0 occ Na+1 1 beq b 0.5\n#endif\n')
    with pytest.raises(TopasInpError) as exc:
        to_structure(read_topas_inp(inp))
    assert "gated.inp" in str(exc.value) and "p21n" in str(exc.value)


# ------------------------------------------- one grammar, on the cell too

#: The cell had its own regex once, and it admitted three of these six. The
#: numbers are `archive file 7`'s monoclinic `p21n` lattice parameter, which
#: that file writes as an equation with TOPAS's evaluated tail — measured: the
#: three equation spellings left `a` out of `phase.cell`, so `to_structure`
#: dropped the phase, and across the archive that lost **320 phases in 15
#: files**, 107 patterns of `archive file 7` among them.
CELL_SPELLINGS = [
    ("a 7.301139", 7.301139, None),
    # a *name* is itself the refine flag — Technical Reference 2.1, "A parameter
    # is flagged for refinement by giving it a name".
    ("a lpa 7.301139", 7.301139, True),
    ("a @ 7.301139", 7.301139, True),
    ("a !lpa 7.301139`", 7.301139, False),
    ("a =mlpa;:7.301139`", 7.301139, True),
    ("a = 7.3;", 7.3, None),
    # An equation resolved through a *declared* parameter inherits that
    # parameter's refine state, because the edge is dependent on it and the
    # edge itself has no flag to read. `prm mlpa 7.30114` names the parameter
    # and so refines it — Technical Reference 2.2, where `prm b1 0.2` is
    # described as a new parameter that will be refined and `prm !b1 0.2` as
    # the held form. This row read `None` for as long as the inheritance was
    # missing, which is a file that refined its cell arriving as one that held
    # it.
    ("a = mlpa;", 7.30114, True),
]


@pytest.mark.parametrize("line, expected, vary", CELL_SPELLINGS)
def test_a_cell_edge_reads_in_every_spelling_the_one_grammar_admits(
        tmp_path, line, expected, vary):
    """The cell is read through the same grammar as every other scalar.

    A second regex for the cell is the failure this PR is about one rank down:
    it disagreed with `_field` on the `= expr;: value` tail, and a phase whose
    `a` is missing is silently absent from the `Structure` while its
    `weight_percent` still reports.
    """
    inp = _inp(tmp_path, "cell.inp",
               f'prm mlpa 7.30114\nstr\nphase_name "p21n"\nspace_group "P121/n1"\n'
               f'{line}\nb 7.5\nc 7.7\nbe 99.1\n'
               'site A1 x 0 y 0 z 0 occ Na+1 1 beq b 0.5\n')
    phase = read_topas_inp(inp).phases[0]
    assert phase.cell["a"] == pytest.approx(expected)
    assert phase.vary.get("a") == vary
    (built,) = to_structure(read_topas_inp(inp)).phases
    assert built.cell.a.value == pytest.approx(expected)


def test_a_cell_min_max_still_reads_when_the_value_is_named(tmp_path):
    """Routing the cell through the one grammar must not lose the window that
    keeps a phase the data cannot see from running away."""
    inp = _inp(tmp_path, "cell.inp",
               'str\nphase_name "P"\nspace_group "P1"\n'
               'a lp_bn 3.616466` min 3.61 max 3.63\n'
               'site A1 x 0 y 0 z 0 occ Na+1 1 beq b 0.5\n')
    phase = read_topas_inp(inp).phases[0]
    assert phase.cell_limits["a"] == (3.61, 3.63)
    assert phase.vary["a"] is True


# --------------------------------------------------------- the lattice macros

#: Every spelling of a lattice macro that a real archive file contains, with
#: the file it came from. A macro is a *specification fact* (io/CLAUDE.md's
#: rule 2), so the argument order is read off these lines and never guessed.
LATTICE_MACROS = [
    # Cubic_ with a named argument — the one form that already worked. Naming
    # the argument refines it: the reference's own macro chapter gives the three
    # spellings side by side (19.1) — `Cubic(4.50671)`, `Cubic(a_lp 4.50671)`,
    # `Cubic(!a_lp 4.50671)` — and 2.1 says which of them is free.
    ("Cubic_(lpa 4.15689)", (4.15689,) * 3 + (90.0,) * 3, True),
    # nameless: `\w*` in front of the value ate the integer part and gave
    # a = 0.15689, the same class as `weight_percent 11.596` → 0.596.
    ("Cubic(10)", (10.0,) * 3 + (90.0,) * 3, None),              # archive file 14:37
    ("Cubic_( 4.15689)", (4.15689,) * 3 + (90.0,) * 3, None),
    # flag with no name: the whole cell came back empty, so the phase vanished.
    ("Cubic(@  4.15692`)", (4.15692,) * 3 + (90.0,) * 3, True),  # archive file 8:54
    ("Cubic_(!lpa 4.15689)", (4.15689,) * 3 + (90.0,) * 3, False),
    # TOPAS's own evaluated tail, inside the macro's parenthesis.
    # an *equation* is a constraint (2.4), not an independent parameter, so a
    # name on one is not the refine flag — only its write-back tick is.
    ("Cubic(=a1;:  5.43416_0.00012)",                            # archive file 9:139
     (5.43416,) * 3 + (90.0,) * 3, None),
    ("Cubic(aLP  11.000000`)",                                   # archive file 10:69
     (11.000000,) * 3 + (90.0,) * 3, True),
    # a = b, c, and γ = 90 — TOPAS writes the two independent lengths in order.
    ("Tetragonal(@  4.500000`, @  2.900000`)",                   # archive file 11:38
     (4.500000, 4.500000, 2.900000, 90.0, 90.0, 90.0), True),
    # a = b, c, and γ = **120**.
    ("Hexagonal(@  3.500000`, @  12.000000`)",                   # archive file 12:87
     (3.500000, 3.500000, 12.000000, 90.0, 90.0, 120.0), True),
    ("Trigonal(  12.500000,   37.500000)",                       # archive file 18:90
     (12.500000, 12.500000, 37.500000, 90.0, 90.0, 120.0), None),
    ("Trigonal(@  12.50000`_0.00010,  @  37.50000`_0.00056)",    # archive file 32:51
     (12.50000, 12.50000, 37.50000, 90.0, 90.0, 120.0), True),
]


@pytest.mark.parametrize("macro, cell, vary", LATTICE_MACROS)
def test_a_lattice_macro_fills_the_cell_it_states(tmp_path, macro, cell, vary):
    """A lattice macro is as much a statement of the cell as an ``a`` line.

    Before this, only ``Cubic_(<name> <value>)`` was read: every other macro
    left ``phase.cell`` empty and ``to_structure`` then *dropped the phase*
    while ``weight_percent`` went on reporting for it, so a QPA table looked
    complete with a phase missing from the `Structure`.
    """
    inp = _inp(tmp_path, "macro.inp",
               f'str\nphase_name "P"\nspace_group "P1"\n{macro}\n'
               'site A1 x 0 y 0 z 0 occ Na+1 1 beq b 0.5\n')
    phase = read_topas_inp(inp).phases[0]
    assert tuple(phase.cell[k] for k in ("a", "b", "c", "al", "be", "ga")) == \
        pytest.approx(cell)
    assert phase.vary.get("a") == vary
    assert len(to_structure(read_topas_inp(inp)).phases) == 1


def test_the_rhombohedral_macro_takes_an_edge_and_an_angle(tmp_path):
    """`Rhombohedral(a_cv, al_cv)` — the argument-order question, answered.

    The reference's lattice-parameter list prints the argument names, and its
    naming convention says a `cv` suffix means "name and/or value", so the stem
    is the cell key: `a_cv` is the edge and `al_cv` the angle. All three edges
    follow the first, all three angles the second — the rhombohedral setting,
    which is the only cell shape one edge and one angle can describe.

    The order was the whole risk. Read the other way round this phase would come
    back with a 55 Å edge and three right angles, which is not a cell any data
    would fit and is exactly the wrong-number-with-nothing-raised this reader
    exists to prevent. It appears in **no** archive file in live text — it is in
    `archive file 17` only inside a `'` comment — so nothing here corroborates it and
    nothing here contradicts it either; the citation is the whole evidence.
    """
    inp = _inp(tmp_path, "rhomb.inp",
               'str\nphase_name "P"\nspace_group "R-3m:R"\n'
               'Rhombohedral(@ 5.4, @ 55.3)\n'
               'site A1 x 0 y 0 z 0 occ Na+1 1 beq b 0.5\n')
    phase = read_topas_inp(inp).phases[0]
    assert tuple(phase.cell[k] for k in ("a", "b", "c")) == \
        pytest.approx((5.4, 5.4, 5.4))
    assert tuple(phase.cell[k] for k in ("al", "be", "ga")) == \
        pytest.approx((55.3, 55.3, 55.3))
    # Unlike every other macro here, the angle *is* an argument, so it carries
    # its own flag rather than being fixed by the symmetry.
    assert phase.vary["a"] is True and phase.vary["al"] is True
    assert len(to_structure(read_topas_inp(inp)).phases) == 1


@pytest.mark.parametrize("macro", [
    "Orthorhombic(@ 5.4, @ 6.1, @ 7.2)",
    "Monoclinic(@ 5.4, @ 6.1, @ 7.2, @ 99.1)",
    "Triclinic(@ 5.4, @ 6.1, @ 7.2, @ 88, @ 99, @ 101)",
])
def test_a_cell_shaped_macro_this_format_does_not_define_is_refused_by_name(
        tmp_path, macro):
    """Guessing a macro's argument order is worse than declining to read it.

    These three are not cell macros of this format at all: the reference's
    lattice-parameter list has exactly four entries and none is among them, and
    across the whole manual the words occur only as English — crystal-system
    labels, and an `Orthorhombic_Bipyramide` bond-length restraint, which is not
    a cell. They occur in no archive file either, live or commented.

    So a file invoking one invokes a macro somebody defined themselves, and
    nothing states which key each argument carries. A wrong order is a wrong
    cell with nothing raised, so the name is refused rather than parsed. The
    enumerated list is the bound: a new name earns support with its own
    citation, never by analogy with the four already there.
    """
    inp = _inp(tmp_path, "undefined.inp",
               f'str\nphase_name "P"\nspace_group "P1"\n{macro}\n'
               'site A1 x 0 y 0 z 0 occ Na+1 1 beq b 0.5\n')
    with pytest.raises(TopasInpError) as exc:
        read_topas_inp(inp)
    assert "undefined.inp" in str(exc.value)
    assert macro.split("(")[0] in str(exc.value)


def test_a_cell_macro_whose_arity_disagrees_is_refused_by_name(tmp_path):
    """Arity is part of what the reference states, so a `Cubic` handed two
    arguments is not a `Cubic` — and *saying so* is the other half.

    The table this replaced took "the first and last argument that parsed",
    which read `Cubic(4.1, 9.9)` as a = b = 4.1 with c = 9.9 — a tetragonal cell
    out of the macro whose entire meaning is that there is one edge. Declining
    to read it is right; `continue`-ing past it was not, because an empty
    `phase.cell` is the *absent* fact, and `to_structure` then said "phase
    states no cell, so it cannot be built". The phase did not state no cell. It
    stated a cell macro this reader will not read, and the message sent the
    reader of it looking for a missing line instead of at the `Cubic` two lines
    up. The stated-but-unreadable `a` line and the sibling `Orthorhombic(...)`
    both refuse by name; this is the same question and now has the same answer.
    """
    inp = _inp(tmp_path, "arity.inp",
               'str\nphase_name "P"\nspace_group "Pm-3m"\nCubic(4.1, 9.9)\n'
               'site A1 x 0 y 0 z 0 occ Na+1 1 beq b 0.5\n')
    with pytest.raises(TopasInpError) as exc:
        read_topas_inp(inp)
    msg = str(exc.value)
    assert "arity.inp" in msg
    # The call is quoted, so the message points at the line that is wrong.
    assert "Cubic(4.1, 9.9)" in msg
    assert "1 argument" in msg and "1 arguments" not in msg
    # And it is *not* the absent-cell message, which would be a different fact.
    assert "states no cell" not in msg


def test_the_undefined_macro_refusal_lists_the_macros_this_reader_reads(tmp_path):
    """A refusal's job is to say what the author may write *here*.

    The message used to enumerate four names — the reference's §19.3.2 list —
    while the reader reads five: `Trigonal` is in the table on §1.3's authority.
    The sentence was true about the reference and false about the reader, and
    the reader is what the author is talking to. Derived from `_CELL_MACROS` so
    the two cannot drift; the citation for each stays where a claim about the
    reference belongs, in that table's comment and in `ATTRIBUTION.md`.
    """
    inp = _inp(tmp_path, "enum.inp",
               'str\nphase_name "P"\nspace_group "P1"\n'
               'Orthorhombic(@ 5.4, @ 6.1, @ 7.2)\n'
               'site A1 x 0 y 0 z 0 occ Na+1 1 beq b 0.5\n')
    with pytest.raises(TopasInpError) as exc:
        read_topas_inp(inp)
    msg = str(exc.value)
    for name in _CELL_MACROS:
        assert name in msg, f"{name} is read but the refusal does not offer it"
    assert "Trigonal" in msg          # the one the four-name sentence dropped
    assert "the reference defines" not in msg
    assert "Type the a/b/c/al/be/ga lines out" in msg


def test_a_lattice_macro_beside_an_explicit_cell_is_not_needed(tmp_path):
    """An `hkl_Is` Pawley block's macro must not overwrite the `str` phase's own
    cell: the archive's `Hexagonal(` occurrences all sit in such a block, in the
    same chunk as a `str` phase that states a, b, c itself."""
    inp = _inp(tmp_path, "both.inp",
               'str\nphase_name "LiAlCl4"\nspace_group "P121/c1"\n'
               'a 7.018696\nb 6.520921\nc 13.019527\nal 90\nbe 93.32175\nga 90\n'
               'site Al1 x 0.70588 y 0.32198 z 0.89924 occ Al+3 1.\n'
               'hkl_Is\nphase_name "hexagonal from Dicvol"\n'
               'Hexagonal(@  3.500000`, @  12.000000`)\nspace_group "P-6m2"\n')
    phase = read_topas_inp(inp).phases[0]
    assert phase.cell["a"] == pytest.approx(7.018696)
    assert phase.cell["c"] == pytest.approx(13.019527)


def test_a_str_block_that_produced_no_cell_refuses_rather_than_dropping(tmp_path):
    """Report or refuse, never drop — and `weight_percent` is why.

    A phase whose cell could not be read used to be skipped by `to_structure`
    with nothing said, while `model.phases` still carried its weight fraction.
    The QPA numbers then look complete with a phase missing from the
    `Structure`, which is worse than the dropped-*site* case this reader
    already makes a hard error.
    """
    inp = _inp(tmp_path, "nocell.inp",
               'str\nphase_name "real"\nspace_group "P1"\na 5.0\n'
               'weight_percent ph1_wtpct 40.0`\n'
               'site A1 x 0 y 0 z 0 occ Na+1 1 beq b 0.5\n'
               'str\nphase_name "cell_less"\nspace_group "P4/mmm"\n'
               'weight_percent ph2_wtpct 60.0`\n'
               'site Sr1 x 0 y 0 z 0 occ Sr+2 1 beq b 0.5\n')
    model = read_topas_inp(inp)
    assert [p.weight_percent for p in model.phases] == pytest.approx([40.0, 60.0])
    with pytest.raises(TopasInpError) as exc:
        to_structure(model)
    assert "nocell.inp" in str(exc.value) and "cell_less" in str(exc.value)


# ------------------------------------------------------------ the encoding

#: One realistic file, written in five encodings. The three a byte-order mark
#: names are read; the two it does not are refused.
_ENCODED = ('r_wp 8.04733245 gof 1.52039055\n'
            'xdd "srm660b.xy"\nCuKa5(0.0001)\n'
            'str\nphase_name "LaB6"\nspace_group "Pm-3m"\n'
            'Cubic_(lpa 4.15689)\nscale ph1_scale 0.000225160497`\n'
            'site La1 x 0 y 0 z 0 occ La 1. beq !bla 0.4389\n')


@pytest.mark.parametrize("codec", ["utf-8", "utf-8-sig", "utf-16"])
def test_a_byte_order_mark_is_decoded_not_read_as_utf8(tmp_path, codec):
    """`read_text(encoding="utf-8")` on a UTF-16 file gives zero phases, and
    `to_structure` then says "a Pawley or indexing-only .inp is legal and has
    none" — a confident wrong diagnosis of a *decode* failure.

    `io.formats.base.decode` is the seam that already answers this, shared with
    `head()` rather than duplicated. All 606 archive files are BOM-free, so
    this is latent rather than measured.
    """
    inp = tmp_path / "enc.inp"
    inp.write_bytes(_ENCODED.encode(codec))
    model = read_topas_inp(inp)
    assert [p.name for p in model.phases] == ["LaB6"]
    assert model.r_wp == pytest.approx(8.04733245)
    assert model.data_files == ["srm660b.xy"]
    assert to_structure(model).phases[0].cell.a.value == pytest.approx(4.15689)


def test_a_bom_immediately_before_the_first_str_still_splits(tmp_path):
    """U+FEFF is category Cf, not `\\s`, so `^\\s*str\\s*$` misses a `str` the
    mark is glued to — the one place a UTF-8 BOM actually breaks this reader."""
    inp = tmp_path / "bomfirst.inp"
    inp.write_bytes(('str\nphase_name "LaB6"\nspace_group "Pm-3m"\n'
                     'Cubic_(lpa 4.15689)\n'
                     'site La1 x 0 y 0 z 0 occ La 1. beq !bla 0.4389\n')
                    .encode("utf-8-sig"))
    assert [p.name for p in read_topas_inp(inp).phases] == ["LaB6"]


@pytest.mark.parametrize("codec", ["utf-16-le", "utf-16-be"])
def test_a_utf16_file_with_no_mark_is_refused_naming_the_file(tmp_path, codec):
    """`io/CLAUDE.md`'s `xy` row settles this: a NUL is refused by name *unless*
    behind a BOM, because ASCII-range UTF-16LE is valid UTF-8 with interleaved
    NULs and no byte-order mark says which of LE and BE it is. Guessing is a
    repair this reader cannot say it made, so it refuses instead."""
    inp = tmp_path / f"{codec}.inp"
    inp.write_bytes(_ENCODED.encode(codec))
    with pytest.raises(TopasInpError) as exc:
        read_topas_inp(inp)
    assert f"{codec}.inp" in str(exc.value)


# ---------------------------------------- the flag grammar, off the one match

def test_the_coordinate_macros_own_flag_is_read(tmp_path):
    """`A1(@xO3, …)` carries its flag *inside* the parenthesis.

    The value grammar was unified and the flag grammar was not, so `refined`'s
    separate regex never looked inside the macro and returned None — which
    `rx.Parameter` then defaults to `vary=False`, i.e. **held**. The tri-state
    this reader argues for collapsed to "held" at the one boundary where the
    file was explicit.
    """
    line = ("site O3 A1(@xO3, 0.00143, 0.00143) A2(!yO3, 0.03550, 0.001) "
            "A3(@zO3, 0.21526, 0.001) occ O 1.0 beq !bval 0.5")
    assert refined("x", line) is True
    assert refined("y", line) is False
    assert refined("z", line) is True
    inp = _inp(tmp_path, "macroflags.inp",
               f'str\nphase_name "P"\nspace_group "P1"\na 5.0\n{line}\n')
    (atom,) = to_structure(read_topas_inp(inp)).phases[0].atoms
    # WP-2341 B2: the reader carries the file's flag again
    assert (atom.x.vary, atom.y.vary, atom.z.vary) == (None, None, None)


def test_a_write_back_backtick_after_an_evaluated_tail_is_read_as_refined(tmp_path):
    """`scale =scph1*scb1;:  0.0844868572\\`` — the backtick sits after the `;:`
    tail, where the flag regex could not reach it. The value was read
    correctly and the flag was lost, which is the same tri-state error one
    field over."""
    inp = _inp(tmp_path, "tail.inp",
               'str\nphase_name "P"\nspace_group "P1"\na 5.0\n'
               'scale =scph1*scb1;:  0.0844868572`\n'
               'site A1 x 0 y 0 z 0 occ Na+1 1 beq b 0.5\n')
    phase = read_topas_inp(inp).phases[0]
    assert phase.scale == pytest.approx(0.0844868572)
    assert phase.vary["scale"] is True
    # WP-2341 B2: the reader carries the file's flag again
    assert to_structure(read_topas_inp(inp)).phases[0].scale.vary is None


# ------------------------------------------------------ occ carries a species

@pytest.mark.parametrize("occ, expected", [
    ("occ Ca+2 @ 0.6", True),        # charged and flagged
    ("occ Ca @ 0.6", True),          # uncharged — the one that worked, by luck
    ("occ Ca+2 !n 0.6", False),
    ("occ Ca !n 0.6", False),        # uncharged but *named*: also lost
    ("occ Si !ph1_Si 0.8000", False),        # archive file 13
    ("occ Na+1 !occ_A1 0.5 vcocc", False),   # named and flagged, plus `vcocc`
    ("occ Na+1 1", None),            # the file says nothing
])
def test_an_occupancys_flag_is_read_whatever_the_species(occ, expected):
    """The grammar has **one** name slot and on an `occ` line the species
    consumes it, so `occ Ca @ 0.6` worked by accident and everything else
    returned None. Widening `_NAME` to admit `+`/`-` is not the fix — it is
    load-bearing everywhere else — so `occ` reads past its species first.

    Incidence: 38 real site lines. `occ Si !ph1_Si 0.8000` is a Si/Ge solid
    solution deliberately **held** at 0.8/0.2, arriving as held-by-default
    rather than held-by-file — and a default cannot be told from a decision.
    """
    assert refined("occ", f"site A1 x 0 y 0 z 0 {occ} beq b 0.5") is expected


def test_a_held_occupancy_reaches_the_structure_as_held(tmp_path):
    inp = _inp(tmp_path, "sige.inp",
               'str\nphase_name "SiGe"\nspace_group "Fd-3m:2"\na 5.45\n'
               'site Si1_Si x 0. y 0. z 0. occ Si !ph1_Si 0.8000 beq b 0.5\n'
               'site Si1_Ge x 0. y 0. z 0. occ Ge @ph1_Ge 0.2000 beq b 0.5\n')
    si, ge = to_structure(read_topas_inp(inp)).phases[0].atoms
    # WP-2341 B2: the reader carries the file's flag again
    assert (si.occ.value, si.occ.vary) == (pytest.approx(0.8), None)
    # WP-2341 B2: the reader carries the file's flag again
    assert (ge.occ.value, ge.occ.vary) == (pytest.approx(0.2), None)


# -------------------------------------------------- a stated zero is a value

def test_a_stated_zero_scale_is_not_replaced_by_the_default(tmp_path):
    """`ph.scale or 1e-4` substitutes a made-up default for a measured zero.

    A phase refined to absent is a state this repo already recognises — the
    `weight_percent cBN_wtpct 0.000` case above — and 20 real phases across 9
    files state `scale 0`. `or` also destroys the difference between "the file
    stated zero" and "the file said nothing", which is the F3 error again.
    """
    inp = _inp(tmp_path, "off.inp",
               'str\nphase_name "cBN_refined_to_absent"\nspace_group "F-43m"\n'
               'a 3.616466\nscale !ph_off 0\n'
               'site N1 x 0 y 0 z 0 occ N 1. beq !bn 0.30441\n')
    model = read_topas_inp(inp)
    assert model.phases[0].scale == 0.0
    scale = to_structure(model).phases[0].scale
    assert scale.value == 0.0
    # WP-2341 B2: the reader carries the file's flag again
    assert scale.vary is None


def test_a_phase_stating_no_scale_still_gets_the_seed(tmp_path):
    """The other half of the tri-state: absent is still the 1e-4 seed."""
    inp = _inp(tmp_path, "noscale.inp",
               'str\nphase_name "P"\nspace_group "P1"\na 5.0\n'
               'site A1 x 0 y 0 z 0 occ Na+1 1 beq b 0.5\n')
    model = read_topas_inp(inp)
    assert model.phases[0].scale is None
    assert to_structure(model).phases[0].scale.value == pytest.approx(1e-4)


# ------------------------------------------------- a keyword is not a symbol

#: A realistic file, whose only *declarations* are the two `prm`s and the named
#: values. Measured on the old sweep: 21 symbols bound from these 30 lines,
#: including `beq`, `bkg`, `gof`, `min`, `max`, `r_wp`, `x`, `y`, `z` and the
#: element symbols `B`, `La`, `N` — each bound to an occupancy of 1.0, so a
#: `prm B` would have silently got boron's occupancy.
_REALISTIC = '''r_wp 8.04733245 gof 1.52039055
xdd "srm660b.xy"
    CuKa5(0.0001)
    Radius(217.5)
    bkg @ 128.4 -33.9 12.6 -4.1 1.9
prm scph1 1.0
prm scb1 0.0844868572
str
    phase_name "LaB6"
    space_group "Pm-3m"
    Cubic_(lpa 4.15689)
    scale ph1_scale 0.000225160497`
    weight_percent ph1_wtpct 17.907`
    CS_L(csl1, 210.4)
    site La1 x 0 y 0 z 0 occ La 1. beq !bla 0.4389
    site B1  x @, 0.19895` y 0.5 z 0.5 occ B 1. beq @, 0.3076`
str
    phase_name "cubic_BN"
    space_group "F-43m"
    a lp_bn 3.616466` min 3.61 max 3.63
    scale ph2_scale 0.00321777397`
    weight_percent cBN_wtpct 82.093`
    site N1 x 0 y 0 z 0 occ N 1. beq @, 0.30441`
'''


@pytest.mark.parametrize("keyword", [
    "a", "b", "c", "x", "y", "z", "beq", "occ", "scale", "weight_percent",
    "bkg", "min", "max", "r_wp", "gof", "site", "prm", "Radius",
])
def test_a_keyword_is_never_bound_as_a_symbol(keyword):
    """The sweep took any `<name> <number>` pair, so every keyword with a bare
    value became a named parameter. Nothing raises when one is then
    substituted into an equation: `_resolve` returns a plausible number."""
    assert keyword not in symbol_table(strip_comments(_REALISTIC))


@pytest.mark.parametrize("species", ["La", "B", "N"])
def test_a_species_is_never_bound_as_a_symbol(species):
    """`occ La 1.` puts the species where the grammar's name slot is, so the
    old sweep bound `La` to 1.0 — and a `prm La` would then have lost to it."""
    assert species not in symbol_table(strip_comments(_REALISTIC))


@pytest.mark.parametrize("declared", [
    "scph1", "scb1", "lpa", "ph1_scale", "ph1_wtpct", "bla", "lp_bn",
    "ph2_scale", "cBN_wtpct", "csl1",
])
def test_every_real_declaration_is_still_bound(declared):
    """The narrowing must not cost a name an equation could reach: a `prm`, a
    `local`, the name slot of a keyword's value, and a macro's named argument
    are all declarations."""
    assert declared in symbol_table(strip_comments(_REALISTIC))


def test_a_prm_outranks_an_earlier_sites_coordinate(tmp_path):
    """`setdefault` means the first binding wins, so a real `prm x 0.9999` lost
    to whatever earlier line happened to write `x <number>` — silently, because
    `_resolve` returns a number."""
    inp = _inp(tmp_path, "collide.inp",
               'str\nphase_name "P"\nspace_group "P1"\na 5.0\n'
               'site A1 x 0.1111 y 0 z 0 occ Na+1 1 beq b 0.5\n'
               'prm x 0.9999\n'
               'site A2 x = x; y 0 z 0 occ Na+1 1 beq b 0.5\n')
    a1, a2 = read_topas_inp(inp).phases[0].sites
    assert a1.x == pytest.approx(0.1111)
    assert a2.x == pytest.approx(0.9999)


def test_an_equation_reaching_a_keyword_refuses_rather_than_inventing(tmp_path):
    """`y = x;` names no parameter this file declares — `x` is a keyword, not a
    symbol — and the old sweep resolved it to the *first* site's x. Refusing is
    the only honest answer: inventing a coordinate is the one outcome worse
    than declining to read the file."""
    inp = _inp(tmp_path, "keyword_ref.inp",
               'str\nphase_name "P"\nspace_group "P1"\na 5.0\n'
               'site A1 x 0.3333 y 0.6667 z 0 occ Na+1 1 beq b 0.5\n'
               'site A2 x 0.1 y = x; z 0 occ Na+1 1 beq b 0.5\n')
    with pytest.raises(TopasInpError) as exc:
        read_topas_inp(inp)
    assert "keyword_ref.inp" in str(exc.value) and "cannot read y" in str(exc.value)


# ------------------------------------------------ a quote is not a comment

@pytest.mark.parametrize("line", [
    r'''xdd "C:\data\o'brien.xy"''',
    r'''phase_name "d'Alembert phase"''',
])
def test_an_apostrophe_inside_a_quoted_string_is_not_a_comment(line):
    """Cutting at the first `'` truncated the string it sat in: a data file
    became `C:\\data\\o` and a phase became `d`. A silently mislabelled phase
    is a wrong answer with nothing raised; incidence in the archive is 0, so
    this is latent."""
    assert strip_comments(line) == line


def test_a_truncated_string_does_not_reach_the_model(tmp_path):
    inp = _inp(tmp_path, "quoted.inp",
               'r_wp 3.2\nxdd "C:\\data\\o\'brien.xy"\n'
               'str\nphase_name "d\'Alembert"\nspace_group "P1"\na 5.0\n'
               'site A1 x 0 y 0 z 0 occ Na+1 1 beq b 0.5\n')
    model = read_topas_inp(inp)
    assert model.data_files == ["C:\\data\\o'brien.xy"]
    assert [p.name for p in model.phases] == ["d'Alembert"]


def test_a_real_trailing_comment_is_still_cut(tmp_path):
    """The other side of the same test: a `'` outside a string still opens a
    comment, which is what rule 1 exists for."""
    assert strip_comments('xdd "sample.xy" \' a real comment') == 'xdd "sample.xy" '
    assert strip_comments("str ' don't") == "str "


# ----------------------------------------------- the geometry is a declaration

@pytest.mark.parametrize("line, geometry", [
    # what actually declares a capillary, quoted from the archive
    ("capillary_u_cm_inv @, 36.0187505", "debye_scherrer"),
    ("capillary_diameter_mm 0.5", "debye_scherrer"),
    ("capillary_parallel_beam", "debye_scherrer"),
    ("Cylindrical_2Th_Correction(@, 0.91181`)", "debye_scherrer"),
    ("Cylindrical_I_Correction(2.64)", "debye_scherrer"),
    # and what does not: a name, a path and a parameter are not declarations
    ('phase_name "Debye_test_material"', None),
    ('xdd "C:/data/debye_run3.xy"', None),
    ("prm capillary_diam 0.7", None),
    ('phase_name "MgO_cylindrical_ref"', None),
])
def test_the_geometry_is_decided_by_a_declaration_not_by_a_name(
        tmp_path, line, geometry):
    """The sniff matched `Cylindrical_|capillary|Debye` case-insensitively over
    the whole file, so a phase called `Debye_test_material` flipped a file
    carrying `Radius(217.5)` and `LP_Factor(26.4)` to `debye_scherrer`.  A
    file that declares no capillary states no geometry, so the field is `None`
    and never the reader's own guess (WP-2369).

    A geometry is declared by a *statement*, so the token has to open a line.
    Incidence in the archive is 0, so this is latent; what the archive does
    show is that `Debye` appears in **no** file, while the tokens above are how
    the 26 capillary files actually say it.
    """
    inp = _inp(tmp_path, "geom.inp",
               f'r_wp 4.1\nRadius(217.5)\nCuKa5(0.0001)\nLP_Factor(26.4)\n{line}\n'
               'str\nphase_name "LaB6"\nspace_group "Pm-3m"\n'
               'Cubic_(lpa 4.15689)\n'
               'site La1 x 0 y 0 z 0 occ La 1. beq !bla 0.4389\n')
    assert read_topas_inp(inp).geometry == geometry


# ------------------------------ a stated key that cannot be read refuses

@pytest.mark.parametrize("key, line", [
    ("a", "a = a*1.0;"),
    ("c", "c = a*1.633;"),
    ("al", "al = nothing_defined;"),
    ("be", "be = 90+nothing_defined;"),
    # `b =Get(a);` used to sit here and is now read — see
    # `test_a_coupled_edge_written_with_get_reads_the_edge_it_names`. `Get`
    # resolves against the keys already read for *this* phase, and this fixture
    # states no `al`, so this row survives for the right reason: the name is out
    # of scope, not the built-in unevaluated. What refuses is `ga` — the key the
    # phase states — and not the `al` it merely references.
    ("ga", "ga =Get(al);"),
])
def test_a_stated_cell_key_that_cannot_be_read_refuses_naming_it(
        tmp_path, key, line):
    """Whether the cell is right must not turn on whether the author *named*
    the edge, which no caller can see.

    Measured: `a 3.000` + `c = a*1.633;` + `ga 120` built c = 3.0 for a stated
    4.899 — 63 % low — because `a` is a keyword and not a symbol, so the
    equation is unresolvable, the key was `continue`d and `to_structure`
    substituted `c["a"]`. The same substitution on an angle makes an
    unresolvable `be = …;` read 90.0, so a monoclinic phase arrives
    orthorhombic with nothing raised. `a` already refused (in `to_structure`,
    for want of a cell); the other five now refuse symmetrically, at read,
    where the line can be named.
    """
    base = "" if key == "a" else "a 3.0\n"
    inp = _inp(tmp_path, "silent.inp",
               f'str\nphase_name "P"\nspace_group "P1"\n{base}{line}\n'
               'site A1 x 0 y 0 z 0 occ Na+1 1 beq b 0.5\n')
    with pytest.raises(TopasInpError) as exc:
        read_topas_inp(inp)
    assert "silent.inp" in str(exc.value)
    assert f"cannot read {key}" in str(exc.value)
    assert line.strip() in str(exc.value)


def test_naming_the_edge_is_what_made_the_difference(tmp_path):
    """The measured pair, side by side: the same cell, written twice.

    `c = lpa*1.633;` resolves because `a lpa 3.000` *declares* `lpa`, so this
    half always worked. Nothing about the file says which spelling the author
    would use, which is why the other half may not answer.
    """
    inp = _inp(tmp_path, "named.inp",
               'str\nphase_name "P"\nspace_group "P63/mmc"\n'
               'a lpa 3.000\nc = lpa*1.633;\nga 120\n'
               'site A1 x 0 y 0 z 0 occ Na+1 1 beq b 0.5\n')
    phase = read_topas_inp(inp).phases[0]
    assert phase.cell["c"] == pytest.approx(4.899)
    assert to_structure(read_topas_inp(inp)).phases[0].cell.c.value == \
        pytest.approx(4.899)


# ---------------------------- a coupled edge, written with the Get built-in

def test_a_coupled_edge_written_with_get_reads_the_edge_it_names(tmp_path):
    """`Get(a)` is the one spelling in which a cell edge may name another edge.

    The reference documents the built-in in its own right — the value of the
    name, searched for locally and then outward — and gives the reason it
    exists: a bare name in an equation reaches a *parameter*, and a cell keyword
    is not one. So this is not a macro being expanded; it is a documented
    function applied to the scope the cell keys already form.

    The archive's own form, from 4 files (the PbPdO2/PdO fits): a tetragonal
    phase writes `a`, then couples `b` to it. Refusing it used to cost the whole
    file, because a stated-but-unreadable key refuses rather than defaulting.
    """
    inp = _inp(tmp_path, "coupled.inp",
               'str\nphase_name "PdO"\nspace_group "P42/mmc"\n'
               'a @ 3.042155`\nb =Get(a);\nc @ 5.337079`\n'
               'site Pd x 0 y 0 z 0 occ Pd 1. beq 0.3\n')
    phase = read_topas_inp(inp).phases[0]
    assert phase.cell["a"] == pytest.approx(3.042155)
    assert phase.cell["b"] == pytest.approx(3.042155)
    assert phase.cell["c"] == pytest.approx(5.337079)
    # The coupled edge is a *dependent* parameter, not a second refined one:
    # `a` carries the flag and `b` states an equation, so `b` gets no `vary`.
    assert phase.vary["a"] is True and "b" not in phase.vary
    built = to_structure(read_topas_inp(inp)).phases[0].cell
    assert built.b.value == pytest.approx(3.042155)


def test_get_couples_all_three_edges_of_a_cubic_phase(tmp_path):
    """Both edges of a cubic phase written longhand — the archive's cBN phase,
    which came back with a = 3.615 and nothing else readable."""
    inp = _inp(tmp_path, "cbn.inp",
               'str\nphase_name "cubic_BN"\nspace_group "F-43m"\n'
               'a @ 3.615081`\nb =Get(a);\nc =Get(a);\n'
               'site B x 0 y 0 z 0 occ B 1. beq 0.3\n')
    cell = read_topas_inp(inp).phases[0].cell
    assert (cell["a"], cell["b"], cell["c"]) == \
        pytest.approx((3.615081, 3.615081, 3.615081))


def _coupling_diags(inp):
    """The `TOPAS_CELL_COUPLING_DROPPED` records one read leaves behind."""
    diags = []
    read_topas_inp(inp, diagnostics=diags)
    return [d for d in diags if d.code == "TOPAS_CELL_COUPLING_DROPPED"]


_COUPLED = ('str\nphase_name "P"\nspace_group "%s"\n'
            'a @ 5.0\nb =Get(a);\nc @ 7.0\nal 90\nbe 90\nga 90\n'
            'site A1 x 0 y 0 z 0 occ Na+1 1 beq b 0.5\n')


def test_a_dropped_cell_coupling_is_reported_not_dropped_in_silence(tmp_path):
    """`Get` resolution copies the **value**; the constraint does not travel.

    Before this round the four archive files that write `b = Get(a);` refused
    outright, so reading them is a repair — and root `CLAUDE.md`'s rule is that
    a reader may repair a file only where it can say that it did. In `P 1`
    nothing ties `b` to `a`: the built model frees `a` and holds `b` at the 5.0
    it was handed, which is a third thing neither the file (they move together)
    nor rietx unaided (both free) would have produced. The channel exists and
    three codes already go down it, so this one does too.
    """
    inp = _inp(tmp_path, "p1.inp", _COUPLED % "P 1")
    diags = _coupling_diags(inp)
    assert len(diags) == 1
    only = diags[0]
    assert only.level == "warning"
    assert only.where == ["phases.P.cell.b"]
    # It names the *pair*, not just "a coupling was lost".
    assert "b" in only.message and "Get(a)" in only.message
    assert "P 1" in only.message           # and the symmetry it asked
    # The value still arrives: this reports the repair, it does not undo it.
    assert read_topas_inp(inp).phases[0].cell["b"] == pytest.approx(5.0)


@pytest.mark.parametrize("sg", ["P 4/m m m", "P42/mmc", "Fm-3m", "P63/mmc"])
def test_a_coupling_the_phases_symmetry_reproduces_is_not_reported(tmp_path, sg):
    """The half that makes the code a fact rather than a reflex.

    Under any of these rietx ties `b <- a` itself through `cell_constraints`, so
    the built model states exactly what the file stated and nothing was dropped.
    Reporting anyway would fire on **every** coupled file in the corroborating
    archive — all 11 couplings across those 4 PbPdO2/PdO fits are tetragonal,
    hexagonal or cubic — and a warning that is always on tells a caller nothing.
    """
    inp = _inp(tmp_path, "sym.inp", _COUPLED % sg)
    assert _coupling_diags(inp) == []


def test_a_coupling_is_followed_to_its_tie_root_before_being_reported(tmp_path):
    """A tie table names one representative, not every pair.

    Cubic ties `b -> a` and `c -> a`, so `c = Get(b);` *is* reproduced even
    though no entry reads `c -> b`. Comparing the two keys against each other
    rather than against their roots would report this one, on a phase whose
    symmetry holds all three edges equal by construction.
    """
    inp = _inp(tmp_path, "root.inp",
               'str\nphase_name "P"\nspace_group "Pm-3m"\n'
               'a @ 4.0\nb =Get(a);\nc =Get(b);\n'
               'site A1 x 0 y 0 z 0 occ Na+1 1 beq b 0.5\n')
    assert _coupling_diags(inp) == []
    assert read_topas_inp(inp).phases[0].cell["c"] == pytest.approx(4.0)


def test_an_unresolvable_symbol_reports_the_coupling_rather_than_assuming_it(
        tmp_path):
    """Not being able to *show* the model carries the tie is not showing it does.

    A symbol this package cannot turn into constraints gets the reported answer,
    because silence here is the claim "rietx ties these anyway" and that claim
    needs a space group behind it. `_symmetry_reproduces` returns False on any
    lookup failure for exactly this reason.
    """
    inp = _inp(tmp_path, "odd.inp", _COUPLED % "not a space group")
    assert len(_coupling_diags(inp)) == 1


def test_the_coupling_record_comes_from_the_keys_own_equation(tmp_path):
    """TOPAS is whitespace-insensitive, so one line may state several keys.

    `a @ 5.0 b =Get(a); c @ 7.0` is three keys on one line. Scanning the *line*
    for `Get(` would attribute `b`'s equation to `a` and to `c` as well and
    report three couplings where the file wrote one — which is why the
    expression travels on the `_Read` that was computed from it.
    """
    inp = _inp(tmp_path, "oneline.inp",
               'str\nphase_name "P"\nspace_group "P 1"\n'
               'a @ 5.0 b =Get(a); c @ 7.0\nal 90 be 90 ga 90\n'
               'site A1 x 0 y 0 z 0 occ Na+1 1 beq b 0.5\n')
    diags = _coupling_diags(inp)
    assert [d.where for d in diags] == [["phases.P.cell.b"]]


def test_a_get_reference_is_not_a_statement_of_the_key_it_names(tmp_path):
    """The trap the two mask views exist for.

    `b = Get(a);` *states* `b` and only *references* `a`. If the scan that
    locates a key saw the referenced name, a phase would be reported as stating
    an edge it never wrote — and on an angle it is worse than cosmetic: this
    fixture states no `al`, so a located-but-unreadable `al` would refuse the
    whole file with a message naming a key the author never typed.
    """
    inp = _inp(tmp_path, "ref.inp",
               'str\nphase_name "P"\nspace_group "P4/mmm"\n'
               'a 3.0\nb =Get(a);\nc 5.0\n'
               'site A1 x 0 y 0 z 0 occ Na+1 1 beq 0.5\n')
    phase = read_topas_inp(inp).phases[0]
    assert sorted(phase.cell) == ["a", "b", "c"]
    assert "al" not in phase.cell and "ga" not in phase.cell


def test_a_get_naming_nothing_in_scope_still_refuses(tmp_path):
    """Widening what can be read has not widened what can be guessed: a name in
    neither the phase's own keys nor the file's symbols resolves to nothing, and
    the key that states it refuses exactly as any other unresolvable value."""
    inp = _inp(tmp_path, "oos.inp",
               'str\nphase_name "P"\nspace_group "P1"\n'
               'a 3.0\nb =Get(never_declared);\n'
               'site A1 x 0 y 0 z 0 occ Na+1 1 beq 0.5\n')
    with pytest.raises(TopasInpError) as exc:
        read_topas_inp(inp)
    assert "cannot read b" in str(exc.value)


def test_get_reaches_the_files_own_symbols_as_the_outer_scope(tmp_path):
    """"…if not found it searches its parent's scope": a `Get` naming a declared
    `prm` resolves through the symbol table, which is this reader's flat stand-in
    for the enclosing scopes."""
    inp = _inp(tmp_path, "prm.inp",
               'prm lp 4.0\nstr\nphase_name "P"\nspace_group "Pm-3m"\n'
               'a =Get(lp);\n'
               'site A1 x 0 y 0 z 0 occ Na+1 1 beq 0.5\n')
    assert read_topas_inp(inp).phases[0].cell["a"] == pytest.approx(4.0)


def test_a_forward_get_reference_refuses_rather_than_reading_zero(tmp_path):
    """The keys are read in a/b/c/al/be/ga order, so `b = Get(c);` above a
    stated `c` cannot resolve. That refuses — the honest answer — rather than
    silently coming back with whatever the partial scope held."""
    inp = _inp(tmp_path, "fwd.inp",
               'str\nphase_name "P"\nspace_group "P4/mmm"\n'
               'a 3.0\nb =Get(c);\nc 5.0\n'
               'site A1 x 0 y 0 z 0 occ Na+1 1 beq 0.5\n')
    with pytest.raises(TopasInpError) as exc:
        read_topas_inp(inp)
    assert "cannot read b" in str(exc.value)


def test_the_mask_still_hides_every_other_macro_argument(tmp_path):
    """A named `lpa` inside `Cubic_(lpa …)` is the macro's argument and not an
    `a` line, and `b =Get(a);` states no `a`: the value is read off the text
    itself, so the mask needs no exemption for it."""
    scan = _cell_search_text('Cubic_(lpa 4.15689)\nOut_X_Ycalc("site.xy")\n')
    assert "lpa" not in scan and "site" not in scan
    assert _cell_search_text("b =Get(a);\n") == "b =      ;\n"


def test_a_cell_key_the_phase_never_states_still_keeps_its_default(tmp_path):
    """The other half of the rule, and it stays unchanged: an **absent** line is
    a different fact from an unreadable one. A cubic phase writes `a` alone."""
    inp = _inp(tmp_path, "cubic.inp",
               'str\nphase_name "W"\nspace_group "Im-3m"\na 3.158949\n'
               'site W1 x 0 y 0 z 0 occ W 1. beq 0.3\n')
    phase = read_topas_inp(inp).phases[0]
    assert list(phase.cell) == ["a"]
    cell = to_structure(read_topas_inp(inp)).phases[0].cell
    assert (cell.b.value, cell.c.value) == pytest.approx((3.158949, 3.158949))
    assert (cell.alpha.value, cell.gamma.value) == pytest.approx((90.0, 90.0))


# ---------------------------- a str chunk ends at the next block opener

def test_a_trailing_pawley_block_lends_the_phase_above_nothing(tmp_path):
    """`re.split(r"^\\s*str\\s*$")` ends a chunk only at the next `str`, so a
    trailing `hkl_Is` belonged to the phase above it and `_read`/`_field` swept
    the whole thing — three of the neighbour's numbers, silently.

    Measured on the real file: `archive file 4` gave
    tungsten b = 3.814 and c = 19.299 off the Nb2O5 block's
    `load hkl_m_d_th2 I` table, where 3.814 is a **d-spacing** column read as a
    cell edge. It is F1's failure mode moved from the cell regex to the block
    splitter, and it reaches the scale and the weight percent too.
    """
    inp = _inp(tmp_path, "bleed.inp",
               'str\n'
               '  phase_name "structural"\n  space_group "Fm-3m"\n  a 4.0\n'
               '  scale @ 0.001\n'
               '  site A1 x 0 y 0 z 0 occ Na+1 1 beq b 0.5\n'
               'hkl_Is\n'
               '  a 3.1\n  c 19.3\n  scale @ 0.00987\n  weight_percent 61.4\n')
    (phase,) = read_topas_inp(inp).phases
    assert phase.cell == {"a": pytest.approx(4.0)}
    assert phase.scale == pytest.approx(0.001)
    assert phase.weight_percent is None
    cell = to_structure(read_topas_inp(inp)).phases[0].cell
    assert (cell.a.value, cell.c.value) == pytest.approx((4.0, 4.0))


@pytest.mark.parametrize("opener", [
    "hkl_Is",           # 139 line-initial occurrences in the archive
    "xo_Is",            # 277
    "xdd \"next.xye\"",  # 609 — a new dataset ends the phase too
    "fit_obj",          # 2
    "str",              # the one it already ended at
])
def test_every_block_opener_ends_the_phase_above_it(tmp_path, opener):
    """A `.inp` has no closing brace, so a phase's text runs to the next block
    opener — of *any* kind, not to the next `str`. The counts are the archive's,
    line-initial and after comment stripping. `macro` is deliberately **not**
    here: it is excised as a definition, not treated as an opener (see
    `test_a_macro_definition_inside_a_str_block_does_not_truncate_the_phase`)."""
    inp = _inp(tmp_path, "openers.inp",
               'str\nphase_name "P"\nspace_group "P1"\na 4.0\n'
               'site A1 x 0 y 0 z 0 occ Na+1 1 beq b 0.5\n'
               f'{opener}\nweight_percent 61.4\nc 19.3\n')
    (phase,) = read_topas_inp(inp).phases
    assert phase.weight_percent is None
    assert "c" not in phase.cell


def test_a_phase_after_a_pawley_block_is_still_read(tmp_path):
    """The splitter must not lose a `str` that follows another block."""
    inp = _inp(tmp_path, "after.inp",
               'str\nphase_name "first"\nspace_group "P1"\na 4.0\n'
               'site A1 x 0 y 0 z 0 occ Na+1 1 beq b 0.5\n'
               'hkl_Is\nphase_name "pawley"\na 3.1\n'
               'str\nphase_name "second"\nspace_group "P1"\na 5.0\n'
               'site B1 x 0 y 0 z 0 occ Cl-1 1 beq b 0.5\n')
    model = read_topas_inp(inp)
    assert [p.name for p in model.phases] == ["first", "second"]
    assert [p.cell["a"] for p in model.phases] == pytest.approx([4.0, 5.0])


def test_a_str_block_with_no_phase_name_is_recorded_not_passed_over(tmp_path):
    """Measured, on `archive file 6`, here without its space group: a `str` block
    stating a cell and two sites and **no** `phase_name` used to arrive named "CaO" with scale 1.0 —
    both read off the `hkl_Is` block below it. That is finding 2 on a real file.

    Ending the chunk at the `hkl_Is` removes the wrong name, and then the
    reader must not go quiet about the block: answering "a Pawley or
    indexing-only .inp is legal and has none" about a file carrying a cell and
    two sites is the same confident wrong diagnosis a UTF-16 decode used to
    get. The block cannot be *named* — taking the neighbour's name is the bug —
    so it is recorded and the refusal quotes it.
    """
    inp = _inp(tmp_path, "unnamed.inp",
               'str\n  a 4.8152\n'
               '  site Ca1 x 0 y 0 z 0 occ Ca+2 1. beq 0.019\n'
               '  site O1 x 0.5 y 0.5 z 0.5 occ O-2 1. beq 0.016\n'
               '#ifdef phase_1_\nhkl_Is\n  phase_name "CaO"\n  scale nb_scale 1`\n'
               '  a 4.8152\n#endif\n')
    model = read_topas_inp(inp)
    assert model.phases == []
    (sb,) = model.skipped_blocks
    # It records what it lacked *and* what it carried (finding 4): the cell it
    # states is exactly what makes it a phase in all but its name.
    assert (sb.lacked, sb.n_sites, sb.cell) == (
        "phase_name or space_group", 2, {"a": 4.8152})
    assert str(sb) == ("a `str` block stating 2 site lines but no phase_name or "
                       "space_group, carrying a cell (a)")
    with pytest.raises(TopasInpError) as exc:
        to_structure(model)
    assert "2 site lines but no phase_name" in str(exc.value)
    assert "indexing-only" not in str(exc.value)


_NAMELESS = ('str\n  a 4.8152\n  space_group "Fm-3m"\n  scale 0.002\n'
             '  site Ca1 x 0 y 0 z 0 occ Ca+2 1. beq 0.019\n'
             '  site O1 x 0.5 y 0.5 z 0.5 occ O-2 1. beq 0.016\n')


def test_a_str_block_with_no_phase_name_is_a_phase_under_a_made_name(tmp_path):
    """TOPAS runs it, so it is a phase (WP-1911). It takes nothing from the
    named block below it, and builds what the named file builds."""
    after = 'hkl_Is\n  phase_name "CaO"\n  scale nb_scale 1`\n  a 4.9\n'
    notes = []
    model = read_topas_inp(_inp(tmp_path, "nameless.inp", "r_wp 9\n" + _NAMELESS + after),
                           diagnostics=notes)
    assert model.skipped_blocks == []
    [note] = [d for d in notes if d.code == "TOPAS_PHASE_UNNAMED"]
    assert (note.level, note.where) == ("info", ["phases.phase 1.name"])
    assert "on line 2 states no phase_name" in note.message
    assert model.phase_datasets == {"phase 1": (None,), "CaO": (None,)}
    said = []
    named = read_topas_inp(_inp(tmp_path, "named.inp", "r_wp 9\n" + _NAMELESS.replace(
        "str\n", 'str\n  phase_name "phase 1"\n') + after), diagnostics=said)
    assert not [d for d in said if d.code == "TOPAS_PHASE_UNNAMED"]
    assert to_structure(model) == to_structure(named)
    assert to_structure(model).phases[0].scale.value == 0.002


def test_a_made_name_is_no_other_phases_name(tmp_path):
    """N counts the ``str`` blocks, and steps over a name the file gives."""
    text = (_NAMELESS + _NAMELESS.replace("str\n", 'str\n  phase_name "phase 3"\n')
            + _NAMELESS + _NAMELESS)
    model = read_topas_inp(_inp(tmp_path, "names.inp", text))
    assert [p.name for p in model.phases] == ["phase 1", "phase 3", "phase 4", "phase 5"]
    assert set(model.phase_datasets) == {p.name for p in model.phases}


@pytest.mark.parametrize("change", [
    ('space_group "Fm-3m"', "mag_space_group 62.448"),
    ('space_group "Fm-3m"', 'space_group "Fm-3m"\n  mag_space_group 62.448'),
    ("beq 0.019", "beq 0.019 mlz 0.4"), ("beq 0.019", "beq 0.019 mag_only"),
    ("a 4.8152\n", "")])
def test_a_nameless_magnetic_or_cell_less_block_is_still_refused(tmp_path, change):
    """A magnetic part finds its nuclear one by name, so neither is named here."""
    model = read_topas_inp(_inp(tmp_path, "mag.inp", _NAMELESS.replace(*change)))
    assert model.phases == []
    assert "phase_name" in model.skipped_blocks[0].lacked
    with pytest.raises(TopasInpError, match="phase_name"):
        to_structure(model)


# -------------------------------------------- STR(...) opens a phase (WP-1433)

_STR_PHASES = ('r_wp 3.2\nxdd "sample.xye"\n'
               'STR(R-3)\nphase_name "corundum"\na 4.76\nc 12.99\n'
               'site Al1 x 0 y 0 z 0.352 occ Al+3 1 beq 0.3\n'
               'STR(Fm-3m, "silicon")\na 5.431\n'
               'site Si1 x 0 y 0 z 0 occ Si 1 beq 0.5\n')


def test_a_phase_opening_with_the_STR_macro_reads_its_phase(tmp_path):
    """Technical Reference §19.3.12: `STR(sg)` "signals the start of structure
    information with a space group of sg", and the reference's own example
    inputs pass the phase's name second (`STR(R_-3_c, "Corundum Al2 O3")`).

    Stands for the archive idiom `STR(R-3)` / `STR(p-1)` opening the phase,
    with `phase_name` below it — 5 archive files. Before WP-1433 such a file
    was refused by name (and before PR #98 it parsed zero phases); now both
    phases arrive with the group the macro states and the name either
    spelling gives."""
    model = read_topas_inp(_inp(tmp_path, "strmacro.inp", _STR_PHASES))
    assert [(p.name, p.space_group) for p in model.phases] == [
        ("corundum", "R-3"), ("silicon", "Fm-3m")]
    assert [s.label for p in model.phases for s in p.sites] == ["Al1", "Si1"]
    assert model.phases[1].cell["a"] == pytest.approx(5.431)
    structure = to_structure(model)
    assert [p.name for p in structure.phases] == ["corundum", "silicon"]


@pytest.mark.parametrize("call, needle", [
    ('STR(######, "#name#")', "template's placeholder"),
    ("STR()", "is neither"),
    ("STR(P1, a, b)", "3 arguments is neither"),
])
def test_an_STR_call_the_reference_does_not_describe_refuses_by_name(
        tmp_path, call, needle):
    """`STR(######, "#name#")` is the archive's template idiom (2 files): a
    slot a script fills before TOPAS runs, so reading `######` as a group would
    hand `to_structure` a symbol no table has. A call with no argument or more
    than two is described nowhere in the reference."""
    inp = _inp(tmp_path, "strbad.inp",
               f'xdd "a.xye"\n{call}\na 5.0\n'
               f'site A1 x 0 y 0 z 0 occ Na+1 1 beq 0.5\n')
    with pytest.raises(TopasInpError, match=re.escape(needle)):
        read_topas_inp(inp)


def test_a_file_defining_its_own_STR_refuses_rather_than_expanding_ours(tmp_path):
    """What TOPAS expands is the file's own body, which this reader does not
    expand — the special case would read the reference's description instead.
    Synthetic: no archive file defines one."""
    inp = _inp(tmp_path, "strown.inp",
               "macro STR(g) { str space_group g scale 2 }\n" + _STR_PHASES)
    with pytest.raises(TopasInpError, match="defines its own `STR` macro"):
        read_topas_inp(inp)


def test_an_own_STR_in_a_dead_branch_is_a_definition_TOPAS_never_reads(tmp_path):
    """#587 review, follow-up 2: `#ifdef CUSTOM` … `macro STR(sg) {…}` …
    `#endif` with `CUSTOM` undefined defines nothing, so the `STR(...)` phases
    read as the reference describes them. Defined, the file's own body is
    what TOPAS expands, and the refusal stands."""
    own = "#ifdef CUSTOM\nmacro STR(g) { str space_group g scale 2 }\n#endif\n"
    model = read_topas_inp(_inp(tmp_path, "strdead.inp", own + _STR_PHASES))
    assert [p.name for p in model.phases] == ["corundum", "silicon"]
    inp = _inp(tmp_path, "strlive.inp", "#define CUSTOM\n" + own + _STR_PHASES)
    with pytest.raises(TopasInpError, match="defines its own `STR` macro"):
        read_topas_inp(inp)


# ---------------------------------------- #prm, #if, #elseif, #out (WP-1433)

_PHASE = ('str\nphase_name "P"\nspace_group "P1"\na 5.0\n'
          'site A1 x 0 y 0 z 0 occ Na+1 1 beq 0.5\n')


def _sites(tmp_path, text, name="hash.inp", diagnostics=None):
    model = read_topas_inp(_inp(tmp_path, name, _PHASE + text),
                           diagnostics=diagnostics)
    return [s.label for p in model.phases for s in p.sites]


def test_if_elseif_chooses_the_branch_the_hash_parameters_select(tmp_path):
    """§19.1.2's own worked example: `#prm space_group_number = 4;` then `#if
    And(space_group_number >= 75, space_group_number <= 142);` … `#elseif`.
    Only the first true branch is live, an `#else` only when none was."""
    text = ("#prm sgn = 99;\n"
            "#if And(sgn >= 75, sgn <= 142);\n"
            "site TET x 0.5 y 0 z 0 occ Na+1 1 beq 0.5\n"
            "#elseif And(sgn >= 16, sgn <= 74);\n"
            "site ORT x 0.5 y 0 z 0 occ Na+1 1 beq 0.5\n"
            "#elseif sgn > 0;\n"
            "site LATE x 0.5 y 0 z 0 occ Na+1 1 beq 0.5\n"
            "#else\n"
            "site ELSE x 0.5 y 0 z 0 occ Na+1 1 beq 0.5\n"
            "#endif\n")
    assert _sites(tmp_path, text) == ["A1", "TET"]
    assert _sites(tmp_path, text.replace("99", "20")) == ["A1", "ORT"]
    assert _sites(tmp_path, text.replace("99", "3")) == ["A1", "LATE"]
    assert _sites(tmp_path, text.replace("99", "-3")) == ["A1", "ELSE"]


def test_out_and_hash_arithmetic_reach_a_condition(tmp_path):
    """The workshop reel files' idiom: `#prm pattern_count = 68;` then `#if
    (#out pattern_count > 1)` and `#if (Run_Number == #out pattern_count -
    1)`. A `#prm` may be a function of other `#prm`s (§19.1.2)."""
    text = ("#prm n = 3;\n#prm twice = 2 * n - 1;\n"
            "#if (#out twice > 4)\nsite BIG x 0.5 y 0 z 0 occ Na+1 1 beq 0.5\n#endif\n"
            "#if (twice == 5) site INLINE x 0.5 y 0.5 z 0 occ Na+1 1 beq 0.5 #endif\n"
            "#if (n - 3) site NOT x 0 y 0.5 z 0 occ Na+1 1 beq 0.5 #endif\n")
    assert _sites(tmp_path, text) == ["A1", "BIG", "INLINE"]


def test_a_hash_parameter_declared_in_a_dead_branch_was_never_declared(tmp_path):
    """The pre-processor reads in order, and dead text is text it never read:
    the workshop file declares `pattern_count` in both arms of an `#ifdef`."""
    text = ("#ifdef TEST\n#prm n = 1;\n#else\n#prm n = 7;\n#endif\n"
            "#if n == 7;\nsite SEVEN x 0.5 y 0 z 0 occ Na+1 1 beq 0.5\n#endif\n")
    assert _sites(tmp_path, text) == ["A1", "SEVEN"]
    assert _sites(tmp_path, "#define TEST\n" + text) == ["A1"]


def test_a_hash_parameter_is_not_a_kernel_parameter(tmp_path):
    """"totally separate to parameters defined using `prm`" (§19.1.2), both
    ways: an `#if` cannot read a kernel `prm`, and the kernel never sees a
    `#prm` — left in the text, `#prm q = 0.25;` read as `prm q` and a site's
    `x = q;` resolved to it."""
    with pytest.raises(TopasInpError, match="no `#prm` declared above it"):
        _sites(tmp_path, "prm k 2\n#if k > 1;\n#endif\n")
    assert "#prm" not in resolve_ifdefs("#prm q = 0.25;\nkeep\n")
    inp = _inp(tmp_path, "leak.inp", "#prm q = 0.25;\n" + _PHASE.replace(
        "x 0 y 0", "x = q; y 0"))
    with pytest.raises(TopasInpError):
        read_topas_inp(inp)


def test_a_condition_in_a_dead_branch_or_a_macro_body_is_not_evaluated(tmp_path):
    """Dead text was never pre-processed, so its `#if` may test anything; a
    macro body's `#if` tests the macro's arguments, which only an expansion
    binds (the reference's recursive `#if (n > 0)` example has that shape),
    and the body is excised whole."""
    text = ("#ifdef OFF\n#if Rand(0, 1) < 0.5;\n#endif\n#endif\n"
            "macro Twice(& n) { #if (n > 0) A #else B #endif }\n")
    assert _sites(tmp_path, text) == ["A1"]


@pytest.mark.parametrize("text, needle", [
    ("#prm ran = Constant(Rand(0,1));\n#if ran < 0.5;\n#endif\n", "`Rand`"),
    ("#if Rand(0, 1) < 0.5;\n#endif\n", "`Rand`"),
    ("#if Constant(Rand(0, 1)) < 0.5;\n#endif\n", "`Rand`"),
    ('#prm s = "Cu";\n#if s == 1;\n#endif\n', "is a string"),
    ('#if "a" == "a";\n#endif\n', "a string condition is not evaluated"),
    ("#prm n = 4;\n#if (Mod(Run_Number, (3 + n)) == 0)\n#endif\n",
     "it calls `Mod`"),
    ("#if 1 < 2 < 3;\n#endif\n", "cannot evaluate past '<'"),
    ("#elseif 1;\n", "`#elseif` with no `#if` open"),
])
def test_an_undecidable_condition_refuses_naming_the_reason(
        tmp_path, text, needle):
    """§19.1.2 shows by example that not every condition has an answer —
    `#prm ran = Constant(Rand(0,1)); #if ran < 0.5;` is legal — so `Rand` and a
    string condition stay refused by name, and so does any function but `And`
    (the workshop `reel_01` file's `Mod(Run_Number, …)`)."""
    with pytest.raises(TopasInpError, match=re.escape(needle)):
        _sites(tmp_path, text)


@pytest.mark.parametrize("text, char", [
    # The #587 review's four cases, each decided from its prefix before.
    ("#prm n = 2;\n#if n % 2 == 1;\n#endif\n", "'%'"),
    ("#prm n = 2;\n#if n = 3;\n#endif\n", "'='"),
    # The same characters in a definition, refused when a condition reads it.
    ("#prm n = 7 % 2;\n#if n == 7;\n#endif\n", "'%'"),
    ("#prm n = 2 = 3;\n#if n == 2;\n#endif\n", "'='"),
    ("#prm n = 2 & 3;\n#if n == 2;\n#endif\n", "'&'"),
    ("#if (1 ! 2);\n#endif\n", "'!'"),
])
def test_a_character_the_evaluator_does_not_know_refuses_by_name(
        tmp_path, text, char):
    """#587 review, item 1: tokenising stopped silently at an unknown
    character, so `#if n % 2 == 1;` and `#if n = 3;` were each decided from
    `n` alone, and `#prm n = 2^3;` stored 2. Every one now refuses, naming the
    character, rather than choosing a branch."""
    with pytest.raises(TopasInpError, match=re.escape(char)) as exc:
        _sites(tmp_path, text)
    assert "not an operator this reader evaluates" in str(exc.value)


@pytest.mark.parametrize("text, needle", [
    ("#prm n = 2;\n#if 3 * n^2 > 5;\n#endif\n", "to the right of `*`"),
    ("#prm n = 2;\n#if 12 / n^2 == 3;\n#endif\n", "to the right of `/`"),
    ("#prm n = 2;\n#if -n^2 < 0;\n#endif\n", "signed value"),
    ("#prm m = 3 * 2^2;\n#if m > 1;\n#endif\n", "to the right of `*`"),
    ("#if (-8)^0.5 > 1;\n#endif\n", "non-integer power"),
    ("#if 0^-1 > 1;\n#endif\n", "divides by zero"),
])
def test_a_power_table_3_1_does_not_order_refuses(tmp_path, text, needle):
    """Table 3-1 states `x^y` with `x^y^z = (x^y)^z`, `x^y*z = (x^y)*z` and
    `x^y/z = (x^y)/z`, and nothing else about its order: `x*y^z` could be
    either grouping, and so could `-x^y`. Those refuse; so does a power with
    no real value."""
    with pytest.raises(TopasInpError, match=re.escape(needle)):
        _sites(tmp_path, text)


_KNOWN = "site YES x 0.5 y 0 z 0 occ Na+1 1 beq 0.5\n"


@pytest.mark.parametrize("condition, live", [
    # The #587 review's `^` cases, which Table 3-1 does order.
    ("#prm n = 2;\n#if n^2 > 5;", False),            # 4 > 5: the #else
    ("#prm n = 2^3;\n#if n == 2;", False),
    ("#prm n = 2^3;\n#if n == 8;", True),
    ("#if 2^3^2 == 64;", True),                       # (2^3)^2, not 2^9
    ("#if 2^3*2 == 16;", True),
    ("#if 2^3/2 == 4;", True),
    ("#if 1 + 2^3 == 9;", True),
    ("#if 2^-1 == 0.5;", True),
    # The operators the evaluator already knew still decide.
    ("#if 7 - 2 * 3 == 1;", True),
    ("#if (1 + 1) * 2 >= 4;", True),
    ("#if 6 / 4 > 1.5;", False),
    ("#if 3 != 3;", False),
    ("#if And(1 <= 2, 2 < 3);", True),
    ("#if -1 < 0;", True),
    ("#prm n = 3;\n#if (#out n + 1) == 4;", True),
])
def test_the_operators_the_evaluator_knows_still_decide(
        tmp_path, condition, live):
    """The positive arm of the refusals above: a known operator decides, and
    the branch taken is the one the arithmetic selects."""
    text = condition + "\n" + _KNOWN + "#else\n#endif\n"
    assert _sites(tmp_path, text) == (["A1", "YES"] if live else ["A1"])


def test_a_condition_ending_before_an_unknown_character_still_reads():
    """The reference's inline `#if (Run_Number) type out.txt`: the condition
    ends at `)`, and the `.` after it is kernel text the evaluator never
    reaches, so it is not refused. Nor is anything after a condition's `;`."""
    text = ("#prm n = 1;\n#if (n == 1) type out.txt\n#endif\n"
            "#if n == 1; x % y\n#endif\n")
    live = resolve_ifdefs(text)
    assert "type out.txt" in live and "x % y" in live


@pytest.mark.parametrize("text, tok", [
    ("#prm n = 2;\n#if n 2 > 3;\n#endif\n", "'2'"),
    ("#prm n = 2;\n#if (n) (2) > 3;\n#endif\n", "'('"),
    ("#prm n = 2;\n#prm m = 1;\n#if n #out m > 3;\n#endif\n", "'#out'"),
    ("#prm n = 2 3;\n#if n == 2;\n#endif\n", "'3'"),
    ("#prm n = 2 (3);\n#if n == 2;\n#endif\n", "'('"),
])
def test_an_implied_multiply_refuses_rather_than_ending_the_condition(
        tmp_path, tok, text):
    """#587 review, round 2: Table 3-1's "Multiply is optional, x*y = x y"
    makes `#if n 2 > 3;` the condition `n*2 > 3`; ending it at `n` chose the
    branch from its prefix and left `2 > 3;` in the live text. A number, a
    `(` or an `#out` straight after a complete equation now refuses."""
    with pytest.raises(TopasInpError, match=re.escape(tok)) as exc:
        _sites(tmp_path, text)
    assert "implied multiply" in str(exc.value)


def test_a_name_after_a_condition_still_ends_it(tmp_path):
    """The positive arm: a *name* after a complete condition is the
    reference's inline form, `#if (Run_Number) type out.txt`, and still reads
    — the condition ends at `)` and the name is kernel text."""
    text = ("#prm n = 1;\n"
            "#if (n == 1) site IN x 0.5 y 0 z 0 occ Na+1 1 beq 0.5 #endif\n"
            "#if (Run_Number) site OUT x 0 y 0.5 z 0 occ Na+1 1 beq 0.5 #endif\n")
    assert _sites(tmp_path, text) == ["A1", "IN"]
    assert "type out.txt" in resolve_ifdefs(
        "#if (Run_Number) type out.txt\n#endif\n#if (1) type out.txt #endif\n")


def test_a_run_number_condition_reads_the_first_run_and_says_so(tmp_path):
    """`Run_Number` is 0 on the first `num_runs` iteration. A file with no
    `num_runs` has one run and nothing to report; the workshop reel file's
    `num_runs = #out pattern_count;` has 68, and later runs pre-process the
    same text differently, so the model is run 0's and a warning says it."""
    gated = ("#if (Run_Number == 0)\nsite FIRST x 0.5 y 0 z 0 occ Na+1 1 beq 0.5\n"
             "#endif\n")
    quiet: list = []
    assert _sites(tmp_path, gated, diagnostics=quiet) == ["A1", "FIRST"]
    assert not [d for d in quiet if d.code == "TOPAS_FIRST_RUN_READ"]
    diags: list = []
    assert _sites(tmp_path, "#prm count = 68;\nnum_runs = #out count ;\n"
                  + gated, diagnostics=diags) == ["A1", "FIRST"]
    (first,) = [d for d in diags if d.code == "TOPAS_FIRST_RUN_READ"]
    assert "num_runs = 68" in first.message and first.level == "warning"


#: One synthesized snippet per file-level keyword `coverage.PREPROCESSOR`
#: declares, appended after a one-site phase.
_PREPROCESSOR_SNIPPETS = {
    "STR": 'STR(Fm-3m, "S")\na 5.0\nsite S1 x 0 y 0 z 0 occ Na+1 1 beq 0.5\n',
    "#define": "#define D\n", "#ifdef": "#ifdef D\n#endif\n",
    "#ifndef": "#ifndef D\n#endif\n", "#else": "#ifdef D\n#else\n#endif\n",
    "#endif": "#ifdef D\n#endif\n", "#prm": "#prm n = 1;\n",
    "#if": "#if 1;\n#endif\n", "#elseif": "#if 0;\n#elseif 1;\n#endif\n",
    "#out": "#prm n = 1;\n#if #out n;\n#endif\n",
    "Run_Number": "#if Run_Number == 0;\n#endif\n",
    "Rand": "#if Rand(0, 1);\n#endif\n", "Mod": "#if Mod(3, 2);\n#endif\n",
    "%": "#if 3 % 2;\n#endif\n",
    "STR(######": 'STR(######, "#name#")\n', "macro STR": "macro STR(g) { }\nSTR(P1)\n",
    "#ifdef !": "#ifdef !D\n#endif\n", "#include": '#include "x.inc"\n',
    "#ingest": '#ingest "x.inc"\n', "#external_INP": '#external_INP "x.inp"\n',
    "#undef": "#undef D\n", "#delete_macros": "#delete_macros { X }\n",
    "#m_if": "#m_if 1;\n", "#m_ifarg": "#m_ifarg x 1\n",
}


@pytest.mark.parametrize("feature, keyword", [
    (f, kw) for f in coverage.PREPROCESSOR for kw in f.keywords])
def test_every_preprocessor_stance_is_what_the_reader_does(
        tmp_path, feature, keyword):
    """`coverage.PREPROCESSOR` declares the file-level reach (WP-1433). A
    declaration nobody checks drifts, so each keyword is exercised: a `READ`
    row reads, a `REFUSED` row refuses at read."""
    inp = _inp(tmp_path, "pp.inp", _PHASE + _PREPROCESSOR_SNIPPETS[keyword])
    if feature.stance is coverage.Stance.READ:
        assert read_topas_inp(inp).phases
    else:
        assert feature.stance is coverage.Stance.REFUSED
        with pytest.raises(TopasInpError):
            read_topas_inp(inp)


# ------------------------------------------ beq: kept, never moved or leaked

def test_a_negative_beq_is_kept_never_clamped(tmp_path):
    """`max(s.beq, 0.0)` moved a stated −0.42 to 0.0 with nothing said.

    A slightly negative refined B is an ordinary outcome of a converged
    refinement — the column absorbs absorption and normalisation error, and 75
    sites across 11 archive files state one. Moving it changes every high-Q
    intensity, so the reader keeps the file's number. ``Atom.biso`` has no
    default bound (WP-1534), so nothing is widened and nothing is said.
    """
    inp = _inp(tmp_path, "negb.inp",
               'str\nphase_name "Co10Ge3O16"\nspace_group "P1"\na 8.3\n'
               'site GE1 x 0 y 0 z 0 occ Ge+4 1 beq bge -0.42`\n')
    model = read_topas_inp(inp)
    assert model.phases[0].sites[0].beq == pytest.approx(-0.42)
    diagnostics = []
    biso = to_structure(model, diagnostics=diagnostics).phases[0].atoms[0].biso
    assert (biso.value, biso.min) == (pytest.approx(-0.42), -math.inf)
    assert not [d for d in diagnostics if "BISO" in d.code]


def test_a_schema_refusal_from_the_cell_or_the_atoms_is_still_converted(tmp_path):
    """`rx.Cell(...)` and the `atoms` comprehension sat **outside** the try that
    exists to convert a schema report into a reader's refusal — one line above
    it — so only the `rx.Phase(...)` call was covered and `beq bA 26.0` reached
    the caller as a raw `pydantic_core.ValidationError`.

    The truncation pin cannot catch this class: a ragged cut rarely leaves a
    well-formed line carrying an out-of-range number, so it is tested directly.
    It was a beq of 26 Å² until `Atom.biso` lost its default bound (WP-1534),
    then an occupancy of 1.8 until `Atom.occ` lost its 1.5 ceiling (WP-2002);
    a negative occupancy is outside the floor of 0 that `Atom.occ` keeps.
    """
    inp = _inp(tmp_path, "outofrange.inp",
               'str\nphase_name "hot"\nspace_group "P1"\na 5.0\n'
               'site A1 x 0 y 0 z 0 occ Na+1 -0.5 beq bA 0.5\n')
    with pytest.raises(TopasInpError) as exc:
        to_structure(read_topas_inp(inp))
    assert "outofrange.inp" in str(exc.value) and "hot" in str(exc.value)


def test_an_occupancy_above_the_old_ceiling_reads(tmp_path):
    """A stated occupancy of 1.8 reads as stated, with no ceiling (WP-2002)."""
    inp = _inp(tmp_path, "full.inp",
               'str\nphase_name "full"\nspace_group "P1"\na 5.0\n'
               'site A1 x 0 y 0 z 0 occ Na+1 1.8 beq bA 0.5\n')
    occ = to_structure(read_topas_inp(inp)).phases[0].atoms[0].occ
    assert (occ.value, occ.min, occ.max) == (pytest.approx(1.8), 0.0, math.inf)


def test_a_beq_above_the_old_ceiling_reads(tmp_path):
    """A stated beq of 26 Å² reads as stated, unbounded (WP-1534)."""
    inp = _inp(tmp_path, "hot.inp",
               'str\nphase_name "hot"\nspace_group "P1"\na 5.0\n'
               'site A1 x 0 y 0 z 0 occ Na+1 1 beq bA 26.0\n')
    diagnostics = []
    structure = to_structure(read_topas_inp(inp), diagnostics=diagnostics)
    biso = structure.phases[0].atoms[0].biso
    assert (biso.value, biso.max) == (pytest.approx(26.0), math.inf)
    assert not [d for d in diagnostics if "BISO" in d.code]


# ------------------------------------------------------------ the robustness pin

def test_a_truncated_inp_never_escapes_as_anything_but_a_topas_error(tmp_path):
    """`io/CLAUDE.md`'s refusal rule, pinned: a reader raises `TopasInpError`
    naming the file, never its parser's exception.

    This is the `test_readers_robust.py` arm one subtree over, and the reason
    it is written down is that the rule is easy to lose — a ragged cut through
    a site line or a macro argument is exactly where a bare `ValueError` or an
    `IndexError` gets out. Bounded to ~200 offsets on purpose: the same sweep
    at every byte offset of seven real archive files (~57 700 truncations) also
    passes, and it is not a test anyone should wait for.
    """
    raw = _REALISTIC.encode("utf-8")
    target = tmp_path / "cut.inp"
    offsets = sorted({round(i * len(raw) / 199) for i in range(200)})
    for n in offsets:
        target.write_bytes(raw[:n])
        try:
            to_structure(read_topas_inp(target))
        except TopasInpError:
            pass
        except Exception as exc:            # noqa: BLE001 — the point of the test
            raise AssertionError(
                f"truncation at {n} of {len(raw)} bytes escaped as "
                f"{type(exc).__name__}: {exc}") from exc


# ============================================================ round-three review
# The grammar is unified per keyword; the scan was still per line, and TOPAS is
# whitespace-insensitive — so a cell or a second site packed onto one line was
# read wrong or dropped. Each reproduction below is the reviewer's own.

# ---------------------------- finding 1: a cell packed onto one line

@pytest.mark.parametrize("cell_line, expected", [
    # `a 5.4 b 6.1 c 7.2` read only `a` and built a=b=c — orthorhombic arrived
    # cubic with nothing raised.
    ("a 5.4 b 6.1 c 7.2", {"a": 5.4, "b": 6.1, "c": 7.2}),
    # the same with parameter names, so `b` is not the line's first token.
    ("a lpa 5.4 b lpb 6.1 c lpc 7.2", {"a": 5.4, "b": 6.1, "c": 7.2}),
    # `al 90 be 90 ga 120` read only `al`, so `ga` defaulted to 90.
    ("a 5.4\nal 90 be 90 ga 120", {"a": 5.4, "al": 90.0, "be": 90.0, "ga": 120.0}),
])
def test_a_cell_packed_onto_one_line_reads_every_key(tmp_path, cell_line, expected):
    """The stated-key refusal was gated on `re.match(rf"\\s*{key}\\b", ln)`, a
    line anchor, so a cell key mid-line was invisible to both the read and the
    refusal. The scan is token-oriented now, after `_cell_search_text` blanks
    the macro parentheses the anchor existed to protect."""
    inp = _inp(tmp_path, "packed.inp",
               f'str\nphase_name "P"\nspace_group "P1"\n{cell_line}\n'
               'site A1 x 0 y 0 z 0 occ Na+1 1 beq b 0.5\n')
    phase = read_topas_inp(inp).phases[0]
    for key, value in expected.items():
        assert phase.cell[key] == pytest.approx(value)


def test_an_orthorhombic_cell_on_one_line_does_not_arrive_cubic(tmp_path):
    """`a 5.4 b 6.1 c 7.2` built a=b=c=5.4 and an orthorhombic phase arrived
    cubic with nothing raised — the reviewer's first example, through the
    build."""
    inp = _inp(tmp_path, "ortho.inp",
               'str\nphase_name "ortho"\nspace_group "Pmmm"\n'
               'a 5.4 b 6.1 c 7.2\n'
               'site A1 x 0 y 0 z 0 occ Na+1 1 beq b 0.5\n')
    cell = to_structure(read_topas_inp(inp)).phases[0].cell
    assert (cell.a.value, cell.b.value, cell.c.value) == \
        pytest.approx((5.4, 6.1, 7.2))


def test_a_hexagonal_gamma_on_a_packed_angle_line_is_not_ninety(tmp_path):
    """`al 90 be 90 ga 120` read `ga` as 90, so a P6/mmm built with gamma 90 and
    the eventual refusal was ParameterTable's, naming the cell rather than the
    file. Read correctly, gamma is 120 and no refusal follows."""
    inp = _inp(tmp_path, "hex.inp",
               'str\nphase_name "hex"\nspace_group "P6/mmm"\n'
               'a 3.6 b 3.6 c 5.9\nal 90 be 90 ga 120\n'
               'site A1 x 0 y 0 z 0 occ Na+1 1 beq b 0.5\n')
    cell = to_structure(read_topas_inp(inp)).phases[0].cell
    assert cell.gamma.value == pytest.approx(120.0)


def test_a_named_macro_argument_is_not_read_as_a_cell_line(tmp_path):
    """The line anchor kept `lpa` inside `Cubic_(lpa …)` off the `a` scan; the
    token scan keeps that by blanking macro parentheses, so even a macro whose
    argument is *literally* `a` is the macro's, not an `a` line."""
    inp = _inp(tmp_path, "namedarg.inp",
               'str\nphase_name "P"\nspace_group "Pm-3m"\n'
               'Cubic_(a 4.15689)\n'
               'site A1 x 0 y 0 z 0 occ Na+1 1 beq b 0.5\n')
    cell = read_topas_inp(inp).phases[0].cell
    assert cell["a"] == pytest.approx(4.15689)   # from the macro, filling b, c
    assert cell["b"] == pytest.approx(4.15689)


# ---------------------------- finding 2: a second site on one line

def test_a_second_site_on_one_line_is_a_second_atom(tmp_path):
    """`site A1 … beq b 0.5 site B1 x 0.5 …` gave one atom, nothing raised — the
    per-line scan matched the line once, and the count guard `len(sites) !=
    len(site_lines)` counted lines, so the missing site was never a line.
    `_SITE_KEYWORDS` already lists `site` as an occupancy terminator, so the
    grammar half knew; the sites are split token-wise now (finding 2)."""
    inp = _inp(tmp_path, "twosite.inp",
               'str\nphase_name "P"\nspace_group "P1"\na 5.0\n'
               'site A1 x 0 y 0 z 0 occ Na+1 1 beq bA 0.5 '
               'site B1 x 0.5 y 0.5 z 0.5 occ Cl-1 1 beq bB 0.8\n')
    sites = read_topas_inp(inp).phases[0].sites
    assert [s.label for s in sites] == ["A1", "B1"]
    assert (sites[1].x, sites[1].y, sites[1].z) == pytest.approx((0.5, 0.5, 0.5))
    assert sites[1].beq == pytest.approx(0.8)
    atoms = to_structure(read_topas_inp(inp)).phases[0].atoms
    assert [a.label for a in atoms] == ["A1", "B1"]


# ---------------------- finding 2: a mixed site keeps every species

def test_a_mixed_site_with_several_occ_tokens_builds_one_atom_per_species(tmp_path):
    """`occ Al+3 0.9 occ Cr+3 0.1` on one line is a mixed site — the two-`site`-
    line spelling already builds two atoms, and this maps to the same
    representation (round-five finding 2). The predecessor returned Al alone,
    silently, and the phase's Z·M was then that of the wrong composition. Three
    occ tokens, same."""
    inp = _inp(tmp_path, "mixed.inp",
               'str\nphase_name "M"\nspace_group "P1"\na 5.0\n'
               'site A1 x 0.1 y 0.2 z 0.3 occ Al+3 0.9 occ Cr+3 0.1 beq b 0.5\n')
    sites = read_topas_inp(inp).phases[0].sites
    assert [(s.species, s.occupancy) for s in sites] == [("Al3+", 0.9), ("Cr3+", 0.1)]
    # the label, coordinates and B are shared, exactly as the two-line form
    assert all(s.label == "A1" for s in sites)
    assert all((s.x, s.y, s.z) == pytest.approx((0.1, 0.2, 0.3)) for s in sites)
    assert all(s.beq == pytest.approx(0.5) for s in sites)
    atoms = to_structure(read_topas_inp(inp)).phases[0].atoms
    assert [a.species for a in atoms] == ["Al3+", "Cr3+"]


def test_three_occ_tokens_on_one_site_build_three_atoms(tmp_path):
    inp = _inp(tmp_path, "tri.inp",
               'str\nphase_name "M"\nspace_group "P1"\na 5.0\n'
               'site A1 x 0 y 0 z 0 occ Al+3 0.8 occ Cr+3 0.1 occ Fe+3 0.1 beq b 0.5\n')
    sites = read_topas_inp(inp).phases[0].sites
    assert [(s.species, s.occupancy) for s in sites] == \
        [("Al3+", 0.8), ("Cr3+", 0.1), ("Fe3+", 0.1)]


def test_a_dropped_second_species_is_a_wrong_cell_mass(tmp_path):
    """The QPA cost the reviewer measured, pinned as a Z·M (= cell_mass): the
    mixed site's second species carries mass, and dropping it changes the
    phase's Z·M and so its Hill-Howard weight fraction. On a constructed two-
    phase mixture the reviewer measured Z·M 147.986 (both species) against
    89.874 (the first alone), a 10.2 wt% error. The construction here is an
    Fm-3m 4a site half Al half Cr: Z·M 157.9553 with both species against
    53.9631 with Al alone."""
    from rietx.optimize.qpa import phase_zmv

    def _zm(line):
        st = to_structure(read_topas_inp(_inp(
            tmp_path, "zm.inp",
            'str\nphase_name "M"\nspace_group "Fm-3m"\na 4.2\n' + line + "\n")))
        ph = st.phases[0]
        return phase_zmv(ph.space_group, ph.cell.lengths_angles(),
                         [(a.species, a.x.value, a.y.value, a.z.value, a.occ.value)
                          for a in ph.atoms]).cell_mass

    both = _zm('site A1 x 0 y 0 z 0 occ Al+3 0.5 occ Cr+3 0.5 beq b 0.5')
    al_only = _zm('site A1 x 0 y 0 z 0 occ Al+3 0.5 beq b 0.5')
    assert both == pytest.approx(157.9553, abs=1e-3)
    assert al_only == pytest.approx(53.9631, abs=1e-3)
    assert both > al_only            # the dropped species was mass, not noise


# ------------------ finding 3: species and occupancy travel together

def test_a_species_takes_its_own_value_not_the_next_occs(tmp_path):
    """`occ Al+3 occ Cr+3 0.1` — the predecessor read the species off match one
    and the value off match two, so **Al** arrived at 0.1, Cr's value (round-
    five finding 3). Each occ token is read once now: Al states no value and
    keeps the format's own 1.0, Cr states 0.1 and keeps it."""
    inp = _inp(tmp_path, "pair.inp",
               'str\nphase_name "M"\nspace_group "P1"\na 5.0\n'
               'site A1 x 0 y 0 z 0 occ Al+3 occ Cr+3 0.1 beq b 0.5\n')
    sites = read_topas_inp(inp).phases[0].sites
    assert [(s.species, s.occupancy) for s in sites] == [("Al3+", 1.0), ("Cr3+", 0.1)]


# ---------------------------- finding 3: the splitter's own guard is blind

def test_a_macro_definition_inside_a_str_block_does_not_truncate_the_phase(tmp_path):
    """A `macro dummy { 1 }` DEFINITION inside a `str` block truncated the phase
    (one atom, `weight_percent None`, silent) because `macro` was treated as a
    block opener, and the per-phase count guard was blind by construction — both
    its numbers came off the same truncated chunk. A macro is excised as a
    definition now, so the phase continues past it (finding 3)."""
    inp = _inp(tmp_path, "macrodef.inp",
               'str\nphase_name "P"\nspace_group "P1"\na 5.0\n'
               'macro dummy { 1 }\n'
               'weight_percent wp 42.0\n'
               'site A1 x 0 y 0 z 0 occ Na+1 1 beq b 0.5\n'
               'site B1 x 0.5 y 0.5 z 0.5 occ Cl-1 1 beq b 0.5\n')
    phase = read_topas_inp(inp).phases[0]
    assert [s.label for s in phase.sites] == ["A1", "B1"]
    assert phase.weight_percent == pytest.approx(42.0)


def test_the_file_level_site_guard_counts_over_the_whole_file(tmp_path):
    """The per-phase guard is computed from the splitter's own output, so it
    cannot see a splitter error. The file-level guard counts `site` tokens over
    `active`, independent of the split (finding 3): a `site` the reader neither
    parsed into a phase nor recorded on a skipped block is refused, naming the
    file."""
    inp = _inp(tmp_path, "guard.inp",
               'str\nphase_name "P"\nspace_group "P1"\na 5.0\n'
               'site A1 x 0 y 0 z 0 occ Na+1 1 beq b 0.5\n'
               'hkl_Is\nphase_name "pawley"\n'
               'site STRAY x 0 y 0 z 0 occ Na+1 1 beq b 0.5\n')
    with pytest.raises(TopasInpError) as exc:
        read_topas_inp(inp)
    assert "guard.inp" in str(exc.value) and "site` tokens" in str(exc.value)


# ---------------------------- finding 4: a skipped phase dropped while one builds

def test_a_nameless_phase_that_carries_a_cell_is_not_dropped_while_another_builds(
        tmp_path):
    """`to_structure` quoted `skipped_blocks` only in the zero-phase branch, so
    a nameless second phase (60 wt%) vanished when the first phase read and the
    totals no longer summed (finding 4). It refuses instead — the choice
    consistent with io/CLAUDE.md's "report or refuse, never drop" where there is
    no diagnostics channel — and the skipped block records the cell, scale and
    weight_percent it carried, not only its site count."""
    inp = _inp(tmp_path, "twophase.inp",
               'str\nphase_name "A"\nspace_group "P1"\na 5.0\n'
               'weight_percent wpA 40.0\n'
               'site A1 x 0 y 0 z 0 occ Na+1 1 beq b 0.5\n'
               'str\na 4.2\n'
               'scale scB 0.01\nweight_percent 60.0\n'
               'site B1 x 0 y 0 z 0 occ Cl-1 1 beq b 0.5\n')
    model = read_topas_inp(inp)
    assert [p.name for p in model.phases] == ["A"]
    (sb,) = model.skipped_blocks
    assert sb.lacked == "phase_name or space_group"
    assert sb.cell["a"] == pytest.approx(4.2)
    assert sb.scale == pytest.approx(0.01)
    assert sb.weight_percent == pytest.approx(60.0)
    with pytest.raises(TopasInpError) as exc:
        to_structure(model)
    assert "twophase.inp" in str(exc.value)
    assert "no longer summing" in str(exc.value)


# ---------------------------- finding 5: beq's 0.5 seed is a builder's, not a fact

def test_a_site_that_states_no_beq_is_none_on_the_model_and_seeded_at_build(tmp_path):
    """`beq` substituted 0.5 where the site line stated none, and a caller could
    not tell it from a stated value though `TopasModel` is "what a .inp states"
    (finding 5). `beq` is `None` on the model now; the 0.5 seed moves to
    `to_structure`. `occ` defaulting to 1.0 is the format's own default and is
    left alone."""
    inp = _inp(tmp_path, "nobeq.inp",
               'str\nphase_name "P"\nspace_group "P1"\na 5.0\n'
               'site A1 x 0 y 0 z 0 occ Na+1 1\n')
    site = read_topas_inp(inp).phases[0].sites[0]
    assert site.beq is None
    assert site.occupancy == pytest.approx(1.0)
    biso = to_structure(read_topas_inp(inp)).phases[0].atoms[0].biso
    assert biso.value == pytest.approx(0.5)


def test_a_stated_beq_is_kept_verbatim_and_not_confused_with_the_seed(tmp_path):
    """The other half: a *stated* beq — including a stated 0.5 — is the file's,
    read as-is, and distinguishable from the absent case above only because the
    absent one is `None`."""
    inp = _inp(tmp_path, "yesbeq.inp",
               'str\nphase_name "P"\nspace_group "P1"\na 5.0\n'
               'site A1 x 0 y 0 z 0 occ Na+1 1 beq b 0.5\n')
    assert read_topas_inp(inp).phases[0].sites[0].beq == pytest.approx(0.5)


# ------------- round-five finding 1: a stated tensor is carried, built on
# opt-in, and never silently replaced by the isotropic seed

ADP_TAIL = 'u11 0.013 u22 0.013 u33 0.013 u12 0 u13 0 u23 0'


@pytest.mark.parametrize("line", [
    'site Na1 x 0 y 0 z 0 occ Na+1 1 adps ' + ADP_TAIL,
    'site Na1 x 0 y 0 z 0 occ Na+1 1 ' + ADP_TAIL,   # bare u11…, no `adps`
])
def test_a_stated_adp_tensor_is_carried_on_the_model(tmp_path, line):
    """`u11 0.013 …` came back with no tensor and `beq` None, and `to_structure`
    then seeded biso 0.5 — for NaCl at U = 0.013 that is B_eq = 8π²·0.013 =
    1.026 read as 0.5, which the reviewer measured at max |ΔI|/I_max 3.6 % and
    +34.7 % on the strongest 90-140° peak, nothing raised (round-five finding
    1). The tensor is carried now, `adps` keyword or not. Convention: TOPAS's
    u_ij are U^ij in Å² — the CIF `_atom_site_aniso_U_ij` convention `AnisoU`
    holds — so the numbers transfer unchanged."""
    inp = _inp(tmp_path, "adp.inp",
               'str\nphase_name "NaCl"\nspace_group "Fm-3m"\na 5.64\n' + line + "\n")
    site = read_topas_inp(inp).phases[0].sites[0]
    assert site.adps == {"u11": 0.013, "u22": 0.013, "u33": 0.013,
                         "u12": 0.0, "u13": 0.0, "u23": 0.0}
    assert site.beq is None


def test_a_stated_tensor_the_caller_did_not_ask_for_is_refused_not_seeded(tmp_path):
    """The hard constraint: what the build may not do is seed 0.5 in silence.
    `to_structure` without `aniso=True` refuses a tensor-stating site by name,
    the same opt-in shape as `structure_from_cif(aniso=...)`."""
    inp = _inp(tmp_path, "adp.inp",
               'str\nphase_name "NaCl"\nspace_group "Fm-3m"\na 5.64\n'
               'site Na1 x 0 y 0 z 0 occ Na+1 1 ' + ADP_TAIL + "\n")
    with pytest.raises(TopasInpError) as exc:
        to_structure(read_topas_inp(inp))
    msg = str(exc.value)
    assert "'Na1'" in msg and "anisotropic" in msg and "aniso=True" in msg


def test_the_opt_in_builds_the_tensor_in_the_cif_u_convention(tmp_path):
    """`aniso=True` builds the `AnisoU` block; biso becomes the schema's inert
    record, which nobody fixed (vary None), valued at the file's beq where stated, else 8π²·U_eq
    from the trace — the CIF path's own fallback — never the 0.5 seed."""
    import math

    inp = _inp(tmp_path, "adp.inp",
               'str\nphase_name "NaCl"\nspace_group "Fm-3m"\na 5.64\n'
               'site Na1 x 0 y 0 z 0 occ Na+1 1 ' + ADP_TAIL + "\n")
    atom = to_structure(read_topas_inp(inp), aniso=True).phases[0].atoms[0]
    assert atom.aniso is not None
    assert atom.aniso.u11.value == pytest.approx(0.013)
    assert atom.aniso.u23.value == pytest.approx(0.0)
    assert atom.biso.value == pytest.approx(8 * math.pi ** 2 * 0.013)  # 1.026
    assert atom.biso.vary is None


def test_switching_a_read_tensor_off_leaves_its_biso_to_the_plan(tmp_path):
    """WP-2435, follow-up 6: the record was written ``vary=False``, so the Biso
    came back as one a person had fixed, and no plan would refine it."""
    inp = _inp(tmp_path, "adp.inp",
               'str\nphase_name "NaCl"\nspace_group "Fm-3m"\na 5.64\n'
               'site Na1 x 0 y 0 z 0 occ Na+1 1 ' + ADP_TAIL + "\n")
    ref = rx.Refinement(to_structure(read_topas_inp(inp), aniso=True),
                        rx.Instrument.debye_scherrer(wavelength=1.5406), history=False)
    structure = ref.structure.model_copy(deep=True)
    structure.phases[0].atoms[0].aniso = None
    ref.edit(structure=structure)
    assert ref.structure.phases[0].atoms[0].biso.vary is None


def test_a_beq_beside_the_tensor_keeps_both_numbers(tmp_path):
    """`beq` beside the tensor used to keep B and silently drop the anisotropy.
    Both are the file's: the tensor builds, and the stated beq is the inert
    isotropic record."""
    inp = _inp(tmp_path, "adpbeq.inp",
               'str\nphase_name "NaCl"\nspace_group "Fm-3m"\na 5.64\n'
               'site Na1 x 0 y 0 z 0 occ Na+1 1 beq b 0.7 ' + ADP_TAIL + "\n")
    model = read_topas_inp(inp)
    assert model.phases[0].sites[0].beq == pytest.approx(0.7)
    assert model.phases[0].sites[0].adps["u11"] == pytest.approx(0.013)
    atom = to_structure(model, aniso=True).phases[0].atoms[0]
    assert atom.aniso.u11.value == pytest.approx(0.013)
    assert atom.biso.value == pytest.approx(0.7)


def test_a_tensor_free_site_is_untouched_by_the_opt_in(tmp_path):
    """A mixed file yields a mixed structure, exactly as the CIF path: the
    opt-in changes nothing for a site that states no tensor."""
    inp = _inp(tmp_path, "mixadp.inp",
               'str\nphase_name "P"\nspace_group "Fm-3m"\na 5.64\n'
               'site Na1 x 0 y 0 z 0 occ Na+1 1 ' + ADP_TAIL + "\n"
               'site Cl1 x 0.5 y 0.5 z 0.5 occ Cl-1 1 beq b 1.2\n')
    na, cl = to_structure(read_topas_inp(inp), aniso=True).phases[0].atoms
    assert na.aniso is not None
    assert cl.aniso is None and cl.biso.value == pytest.approx(1.2)


def test_an_adp_components_refine_flag_travels_with_its_value(tmp_path):
    inp = _inp(tmp_path, "adpflag.inp",
               'str\nphase_name "P"\nspace_group "Fm-3m"\na 5.64\n'
               'site Na1 x 0 y 0 z 0 occ Na+1 1 '
               'u11 @ 0.013 u22 0.013 u33 !u33f 0.013 u12 0 u13 0 u23 0\n')
    atom = to_structure(read_topas_inp(inp), aniso=True).phases[0].atoms[0]
    # WP-2341 B2: the reader carries the file's flag again
    assert atom.aniso.u11.vary is None
    # WP-2341 B2: the reader carries the file's flag again
    assert atom.aniso.u33.vary is None


def test_a_stated_tensor_component_the_reader_cannot_resolve_refuses(tmp_path):
    """Finding 4's rule reaches the tensor: a stated u_ij that cannot be read
    refuses naming the component and the line, rather than becoming a 0."""
    inp = _inp(tmp_path, "adpbad.inp",
               'str\nphase_name "P"\nspace_group "Fm-3m"\na 5.64\n'
               'site Na1 x 0 y 0 z 0 occ Na+1 1 u11 =mystery; u22 0.01 u33 0.01\n')
    with pytest.raises(TopasInpError) as exc:
        read_topas_inp(inp)
    assert "cannot read u11" in str(exc.value)


def test_a_partial_tensor_with_a_missing_diagonal_is_refused(tmp_path):
    """An off-diagonal the file omits is 0 by the format's convention; a
    *diagonal* it omits has no default this reader may invent."""
    inp = _inp(tmp_path, "adppart.inp",
               'str\nphase_name "P"\nspace_group "Fm-3m"\na 5.64\n'
               'site Na1 x 0 y 0 z 0 occ Na+1 1 u11 0.013 u22 0.013\n')
    with pytest.raises(TopasInpError) as exc:
        to_structure(read_topas_inp(inp), aniso=True)
    assert "partial anisotropic tensor" in str(exc.value)


# The archive's live anisotropic spelling is the six-slot positional
# `ADPs { u11 u22 u33 u12 u13 u23 }` brace block (6 files), not the named
# form. The slot order is archive-evidenced: `archive file 2:187` names its
# slots `A1_u11 … A1_u23` in exactly that order, and `archive file 3:73`
# names slots 1, 2, 3 and 6 `u11A`/`u22A`/`u33A`/`u23A` with the two zeros
# in the u12/u13 positions. Each fixture below is a real file's spelling.

def test_the_positional_adps_brace_block_reads_in_slot_order(tmp_path):
    """`archive file 2`'s spelling: named slots, each with a `min … max=…;`
    window (inert on AnisoU, skipped) and `_LIMIT_*` annotations."""
    inp = _inp(tmp_path, "named_adps.inp",
               'str\nphase_name "P"\nspace_group "P1"\na 5.0\n'
               'site A1 x 0.21111 y 0.18888 z 0 occ Na 1.0 ADPs { '
               'A1_u11  0.02000` min 0.0001 max=0.1; '
               'A1_u22  0.00700` min 0.0001 max=0.1; '
               'A1_u33  0.00800` min 0.0001 max=0.1; '
               'A1_u12  0.00300`_LIMIT_MIN_0.0001 min 0.0001 max=0.1; '
               'A1_u13  0.01500` min 0.0001 max=0.1; '
               'A1_u23  0.00100`_LIMIT_MIN_0.0001 min 0.0001 max=0.1; }\n')
    site = read_topas_inp(inp).phases[0].sites[0]
    assert site.adps == pytest.approx({"u11": 0.02000, "u22": 0.00700,
                                       "u33": 0.00800, "u12": 0.00300,
                                       "u13": 0.01500, "u23": 0.00100})
    assert site.vary["u11"] is True          # the write-back backtick


def test_a_positional_slot_carries_its_own_flag_and_evaluated_tail(tmp_path):
    """`archive file 3`'s second spelling: `=u11A;: 0.00600` evaluated
    tails, bare `0 0` for the u12/u13 slots, and a named sixth slot."""
    inp = _inp(tmp_path, "tailed_adps.inp",
               'str\nphase_name "P"\nspace_group "P1"\na 5.0\n'
               'site A2 x 0.25 y 0.55555 z 0.25 occ Na 1 ADPs { '
               '=u11A;:  0.00600`_0.00040 =u22A;:  0.00000`_0.00035 '
               '=u33A;:  0.00200`_0.00035 0 0 u23A -0.00150`_0.00059 }\n')
    site = read_topas_inp(inp).phases[0].sites[0]
    assert site.adps == pytest.approx({"u11": 0.00600, "u22": 0.0,
                                       "u33": 0.002, "u12": 0.0,
                                       "u13": 0.0, "u23": -0.00150})


def test_an_adps_slot_this_reader_cannot_resolve_refuses(tmp_path):
    """One archive spelling ties `ADPs` slots with `= Get(u33);`, a
    TOPAS function this reader does not have — a stated slot it cannot resolve,
    refused by finding 4's rule rather than substituted."""
    inp = _inp(tmp_path, "tied_adps.inp",
               'str\nphase_name "P"\nspace_group "P1"\na 5.0\n'
               'site O1 x 0.5 y 0 z 0 occ O-2 1 ADPs { '
               'o1_u11  0.01800`_0.00053 = Get(u33); o1_u33  0.06000`_0.00046 '
               '= 0; = 0; = 0; }\n')
    with pytest.raises(TopasInpError) as exc:
        read_topas_inp(inp)
    assert "ADPs block" in str(exc.value)


def test_an_adps_block_that_is_not_six_slots_refuses(tmp_path):
    inp = _inp(tmp_path, "five.inp",
               'str\nphase_name "P"\nspace_group "P1"\na 5.0\n'
               'site X1 x 0 y 0 z 0 occ O 1 ADPs { 0.01 0.01 0.01 0 0 }\n')
    with pytest.raises(TopasInpError) as exc:
        read_topas_inp(inp)
    assert "ADPs block" in str(exc.value)


def test_a_bare_adps_keyword_with_no_readable_components_refuses(tmp_path):
    """`ADPs` alone tells TOPAS to generate the tensor at run time: the file
    says "anisotropic" and states no numbers this reader could carry."""
    inp = _inp(tmp_path, "bare.inp",
               'str\nphase_name "P"\nspace_group "P1"\na 5.0\n'
               'site X1 x 0 y 0 z 0 occ O 1 adps\n')
    with pytest.raises(TopasInpError) as exc:
        read_topas_inp(inp)
    assert "no tensor components" in str(exc.value)


# ------------- round-five finding 4: a stated occ/beq that cannot be read refuses

@pytest.mark.parametrize("line, key", [
    ('site A1 x 0 y 0 z 0 occ Na+1 =mystery; beq b 0.5', "occ"),
    ('site A1 x 0 y 0 z 0 occ Na+1 1 beq =mystery;', "beq"),
])
def test_a_stated_occ_or_beq_the_reader_cannot_resolve_refuses(tmp_path, line, key):
    """`x =mystery;` already refuses, naming the line; `occ =mystery;` returned
    1.0 and `beq =mystery;` returned None → seeded 0.5, both silently (round-five
    finding 4). The established rule — a stated key that could not be read refuses
    naming the key and the line, an absent key keeps its default — now reaches
    occ and beq."""
    inp = _inp(tmp_path, "unresolvable.inp",
               'str\nphase_name "P"\nspace_group "P1"\na 5.0\n' + line + "\n")
    with pytest.raises(TopasInpError) as exc:
        read_topas_inp(inp)
    msg = str(exc.value)
    assert "unresolvable.inp" in msg
    assert f"cannot read {key}" in msg
    assert line in msg                       # the offending line, named


def test_an_absent_occ_or_beq_still_keeps_its_default_not_a_refusal(tmp_path):
    """The other side of the same rule: a site that *omits* beq keeps the None
    that seeds 0.5, and an occupancy the file omits keeps 1.0 — an absent key is
    the file's own claim, not a value the reader could not read."""
    inp = _inp(tmp_path, "absent.inp",
               'str\nphase_name "P"\nspace_group "P1"\na 5.0\n'
               'site A1 x 0 y 0 z 0 occ Na+1\n')     # no beq, no occ value
    site = read_topas_inp(inp).phases[0].sites[0]
    assert site.beq is None and site.occupancy == pytest.approx(1.0)


# ---------------------------- finding 6: an absent writer is not a claim

# ---------------------------- the `'/*` idiom (coordinator finding)

def test_strip_comments_apostrophe_delimiters_are_not_block_comments():
    """A `/*` or `*/` preceded on its line by an unquoted `'` is comment text,
    not a delimiter — the `'/*` idiom comments out the block-comment delimiter
    itself, so the text between `'/*` and `'*/` is live. Stripping `/* */` first
    deleted it; the one-pass scan sees the `'` first."""
    out = strip_comments("'/*\nkeepme\n'*/")
    assert "keepme" in out
    # a real /* */ block is still removed, and a real trailing ' still cuts
    assert "gone" not in strip_comments("/* gone */\nkeepme")
    assert strip_comments('"/*not a comment*/"') == '"/*not a comment*/"'


def test_the_apostrophe_block_comment_idiom_keeps_the_phase_active(tmp_path):
    """Built from a minimal reproduction of the archive idiom, where `'/*` and
    `'*/` hold three refinements in one input and enable one of them.
    `strip_comments` removed `/* */` first and deleted the active phase; the fix
    reads it."""
    inp = _inp(tmp_path, "idiom.inp",
               "' a header\n"
               "/* la 1 lo 0.7093 */\n"          # a real block comment: dead
               "'/*\n"
               'str\nphase_name "trigonal phase"\nspace_group "R-3cH"\n'
               'a 5.0`\nb 5.0`\nc 13.0`\nal 90 be 90 ga 120\n'
               'site A1 x 0 y 0 z 0.25 occ Na+1 .5 beq bl 1.0\n'
               "'*/\n")
    model = read_topas_inp(inp)
    assert [p.name for p in model.phases] == ["trigonal phase"]
    assert model.wavelength is None          # the real /* */ block was stripped
    assert model.phases[0].cell["c"] == pytest.approx(13.0)


# ============================================================= round-four review
# The token scan put the whole safety of the scan onto the mask, and the mask was
# line-wise while the scan was token-wise — this round's own asymmetry one level
# down. One masked text is built once and every token scan reads it; the tests
# here pin what survives it, and the three regressions the hole let through.
# Each reproduction is the reviewer's own, measured against round two `2a69f76`.


# ---------------------------- the mask, pinned directly

def test_the_mask_blanks_the_space_group_value_so_a_letter_is_not_a_cell_key():
    """The invariant is the mask now, so it is pinned without a whole file: an
    unquoted Hermann-Mauguin symbol's value is blanked over the same span the
    reader's `space_group` regex reads, so `/c 1` is never a `c` token — while
    the real `a`/`b`/`c` lines and the `site` token survive for the scans that
    need them."""
    chunk = ('phase_name x\nspace_group P 1 21/c 1\n'
             'a 5.0\nb 6.0\nc 7.0\nsite A1 x 0 y 0 z 0 occ Na+1 1\n')
    base = _masked(chunk)
    assert "21/c" not in base                       # the symbol's value is gone
    assert "\na 5.0\n" in "\n" + base + "\n"         # real cell lines survive
    assert "b 6.0" in base and "c 7.0" in base
    assert re.search(r"\bsite\b", base)              # the site token survives


def test_the_cell_mask_blanks_a_site_segment_not_a_site_line():
    """A site whose fields continue on the next line has the whole *segment*
    blanked for the cell scan — the `b` naming `beq`'s value is gone — but a real
    `b`/`c` line resuming below the site block is not, because the segment ends
    where the edges resume at a line start."""
    chunk = ('site A1 x 0 y 0 z 0 occ Na+1 1\n     beq b 0.5\n'
             'a 5.0\nb 6.0\nc 7.0\n')
    cell = _cell_search_text(chunk)
    assert "beq" not in cell                          # the continuation is gone
    assert "b 6.0" in cell and "c 7.0" in cell        # the cell resuming survives
    # but the base mask keeps the site token, for the split and the count
    assert re.search(r"\bsite\b", _masked(chunk))


def test_the_mask_blanks_the_word_site_in_a_path_or_macro_but_keeps_a_real_one():
    """A `site` inside a quoted path or a macro argument is not a site token, so
    neither the file-level count nor the split may see it; a real one must."""
    base = _masked('xdd "C:\\data\\site\\run1.xy"\nOut_X_Ycalc("site.xy")\n'
                   'site A1 x 0 y 0 z 0 occ Na+1 1\n')
    assert len(re.findall(r"\bsite\b", base)) == 1    # only the real one


# ---------------------------- finding 1: an unquoted Hermann-Mauguin symbol

@pytest.mark.parametrize("sg, key, value", [
    # the full monoclinic spellings TOPAS and GSAS write out carry a lattice
    # letter immediately followed by a number, so `/c 1` read c = 1.0 and `/a 1`
    # read a = 1.0 — every d-spacing wrong, nothing raised.
    ("P 1 21/c 1", "c", 7.0),
    ("P 1 21/a 1", "a", 5.0),
])
def test_an_unquoted_hermann_mauguin_symbol_is_not_read_as_a_cell_key(
        tmp_path, sg, key, value):
    """`space_group P 1 21/c 1` read `/c 1` as c = 1.0: the symbol sits above the
    cell and the loop takes the first line that reads, so it won. The mask blanks
    the value over the span the reader's own regex consumes, so the real `c 7.0`
    line is the first `c` left (finding 1)."""
    inp = _inp(tmp_path, "hm.inp",
               f'str\nphase_name x\nspace_group {sg}\n'
               'a 5.0\nb 6.0\nc 7.0\nbe 99.0\n'
               'site A1 x 0 y 0 z 0 occ Na+1 1 beq b 0.5\n')
    phase = read_topas_inp(inp).phases[0]
    assert phase.cell[key] == pytest.approx(value)
    assert phase.space_group == sg                # the symbol itself is preserved


def test_a_quoted_hermann_mauguin_symbol_stays_safe(tmp_path):
    """Quoted symbols were already safe, because strings are blanked; keep it."""
    inp = _inp(tmp_path, "hmq.inp",
               'str\nphase_name x\nspace_group "P21/a"\n'
               'a 5.0\nb 6.0\nc 7.0\nbe 99.0\n'
               'site A1 x 0 y 0 z 0 occ Na+1 1 beq b 0.5\n')
    phase = read_topas_inp(inp).phases[0]
    assert (phase.cell["a"], phase.cell["c"]) == pytest.approx((5.0, 7.0))


# ---------------------------- finding 2: a site declaration continues past the line

def test_a_beq_name_on_a_continuation_line_is_not_read_as_a_cell_edge(tmp_path):
    """`beq b 0.5` on its own line left the `b` naming the parameter exposed, and
    a cubic phase — which states no `b` line for the real value to win with —
    read b = 0.5 as a cell edge. Blanked as a site *segment*, `b` stays tied to
    `a` (finding 2)."""
    inp = _inp(tmp_path, "cont_b.inp",
               'str\nphase_name cubic\nspace_group Fm-3m\na 4.0\n'
               'site A1 x 0 y 0 z 0 occ Na+1 1\n     beq b 0.5\n')
    model = read_topas_inp(inp)
    assert "b" not in model.phases[0].cell        # not stated; not leaked
    assert to_structure(model).phases[0].cell.b.value == pytest.approx(4.0)


def test_a_beq_name_ga_on_a_continuation_line_is_not_read_as_an_angle(tmp_path):
    """The same for `beq ga 0.5` on a gallium site: `ga` stayed 90°, not 0.5°."""
    inp = _inp(tmp_path, "cont_ga.inp",
               'str\nphase_name cubic\nspace_group Fm-3m\na 4.0\n'
               'site A1 x 0 y 0 z 0 occ Ga+3 1\n     beq ga 0.5\n')
    model = read_topas_inp(inp)
    assert "ga" not in model.phases[0].cell
    assert to_structure(model).phases[0].cell.gamma.value == pytest.approx(90.0)


def test_a_site_block_above_the_cell_lines_does_not_leak_into_the_cell(tmp_path):
    """The site block sits *above* the cell here, so `beq b 0.5` was read as
    b = 0.5 before the real `b 6.0` below it. The segment ends where the edges
    resume at a line start, so `b` is 6.0 — the one place "blank to block end"
    would have blanked the real cell and defaulted it (finding 2)."""
    inp = _inp(tmp_path, "above.inp",
               'str\nphase_name ortho\nspace_group Pmmm\n'
               'site A1 x 0 y 0 z 0 occ Na+1 1\n     beq b 0.5\n'
               'a 5.0\nb 6.0\nc 7.0\n')
    phase = read_topas_inp(inp).phases[0]
    assert (phase.cell["a"], phase.cell["b"], phase.cell["c"]) == \
        pytest.approx((5.0, 6.0, 7.0))
    assert phase.sites[0].beq == pytest.approx(0.5)   # still read as the site's B


# ---------------------------- finding 3: the other scans must use the mask too

def test_a_path_containing_site_above_a_block_does_not_trigger_the_count(tmp_path):
    """`xdd "C:\\data\\site\\run1.xy"` above the block had the file-level guard
    count a `site` token the file never stated and refuse a file that dropped no
    site — the confident wrong diagnosis with its sign flipped. The count reads
    the mask now, so the word in the path is gone (finding 3)."""
    inp = _inp(tmp_path, "pathsite.inp",
               'xdd "C:\\data\\site\\run1.xy"\n'
               'str\nphase_name P\nspace_group P1\na 5.0\n'
               'site A1 x 0 y 0 z 0 occ Na+1 1 beq b 0.5\n')
    model = read_topas_inp(inp)                    # no refusal
    assert [s.label for s in model.phases[0].sites] == ["A1"]


def test_a_macro_string_containing_site_inside_a_block_is_not_split_as_a_site(
        tmp_path):
    """`Out_X_Ycalc("site.xy")` inside the block had the split cut a bogus segment
    and raise "no label/occ in site: 'site.xy\\")'". The split takes its
    boundaries off the mask, where the macro's string is blanked, so only the
    real site is a site (finding 3)."""
    inp = _inp(tmp_path, "macrostr.inp",
               'str\nphase_name P\nspace_group P1\na 5.0\n'
               'Out_X_Ycalc("site.xy")\n'
               'site A1 x 0 y 0 z 0 occ Na+1 1 beq b 0.5\n')
    model = read_topas_inp(inp)                    # no refusal
    assert [s.label for s in model.phases[0].sites] == ["A1"]


# ---------------------------- housekeeping: the refusal agrees with itself

@pytest.mark.parametrize("second_blocks, n_carrying, n_building, singular", [
    # one nameless block carrying a cell, one named phase building: both singular.
    ('str\na 4.2\nsite B1 x 0 y 0 z 0 occ Cl-1 1 beq b 0.5\n',
     1, 1, True),
    # two nameless blocks carrying a cell: the noun and the verb both pluralise.
    ('str\na 4.2\nsite B1 x 0 y 0 z 0 occ Cl-1 1 beq b 0.5\n'
     'str\na 3.9\nsite C1 x 0 y 0 z 0 occ Cl-1 1 beq b 0.5\n',
     2, 1, False),
])
def test_the_dropped_block_refusal_agrees_in_number(
        tmp_path, second_blocks, n_carrying, n_building, singular):
    """The refusal pluralised its nouns but not its verbs — "1 `str` block here
    state a cell" and "1 other phase build" — and, once the verbs were fixed,
    still not its pronouns: "1 block … so **they** cannot be built — and
    dropping **them**". All three agree now, singular and plural."""
    inp = _inp(tmp_path, "agree.inp",
               'str\nphase_name "A"\nspace_group "P1"\na 5.0\n'
               'weight_percent wpA 40.0\n'
               'site A1 x 0 y 0 z 0 occ Na+1 1 beq b 0.5\n' + second_blocks)
    with pytest.raises(TopasInpError) as exc:
        to_structure(read_topas_inp(inp))
    msg = str(exc.value)
    if singular:
        assert "block here states a cell" in msg
        assert "so it cannot be built" in msg
        assert "dropping it while" in msg
        assert "other phase builds would" in msg
    else:
        assert "blocks here state a cell" in msg
        assert "so they cannot be built" in msg
        assert "dropping them while" in msg
        assert "other phase builds would" in msg


# ------------- round-six: the grammar's own `site` keyword list (F5)


@pytest.mark.parametrize("tail, occupancy", [
    # the measured case that put `beq` on the list in the first place
    ("occ Sr+2 beq 0.765", 1.0),
    # the twelve the technical reference names and this reader did not:
    # `[mlx E] [mly E] [mlz E] [mg E]`
    ("occ Fe+3 mlx 2.5 mly 0 mlz 0", 1.0),
    # `Tmin_max_r` — `[min_r #] [max_r #]`
    ("occ Na+1 min_r 1.2", 1.0),
    # `[occ $atom E [beq E] [scale_occ E]]` — scale_occ is occ's own child
    ("occ Ca+2 scale_occ 0.5", 1.0),
    # `[adps_scale E]`, and `[inter !E #]`, `[track !E]`, `[layer $layer]`
    ("occ O-2 adps_scale 2.0", 1.0),
    ("occ O-2 inter 3.0", 1.0),
    ("occ O-2 track 1", 1.0),
    # `[g !N] [q E] [s E]` and `[co #]` — one letter each, and each a number
    ("occ Cl-1 q 0.5", 1.0),
    ("occ Cl-1 co 6", 1.0),
    # a stated occupancy still reads, in front of every one of them
    ("occ Sr+2 0.75 mlx 2.5", 0.75),
    ("occ Sr+2 0.75 min_r 1.2", 0.75),
])
def test_a_site_keyword_the_grammar_names_never_becomes_the_occupancy(
        tmp_path, tail, occupancy):
    """A site keyword missing from the terminator set is read as the
    occupancy's value — the failure `beq` already had, generalised.

    The list is the technical reference's `Tstr_details` `site` node, not a set
    collected from the archive: every site in the 606 files states its
    occupancy, so none of these misreads there and the archive could never have
    found them. The format's own 1.0 default is what an `occ` stating no value
    keeps (established in round two); the wrong answer is the neighbour's number
    arriving in its place, silently, on a site the reader then builds.
    """
    inp = _inp(tmp_path, "sitekw.inp",
               'str\nphase_name "P"\nspace_group "P1"\na 5.0\n'
               f'site A1 x 0 y 0 z 0 {tail}\n')
    (phase,) = read_topas_inp(inp).phases
    (site,) = phase.sites
    assert site.occupancy == pytest.approx(occupancy)


def test_the_ADPs_spelling_still_terminates_an_occupancy(tmp_path):
    """`adps` carries a scoped case-insensitive flag rather than two entries,
    because the archive spells it both ways — six files, `adps` and `ADPs`. A
    case-sensitive list would have re-opened exactly the hole it closed."""
    inp = _inp(tmp_path, "adpscase.inp",
               'str\nphase_name "P"\nspace_group "P1"\na 5.0\n'
               'site A1 x 0 y 0 z 0 occ Ca+2 ADPs { 0.01 0.01 0.01 0 0 0 }\n')
    (phase,) = read_topas_inp(inp).phases
    (site,) = phase.sites
    assert site.occupancy == pytest.approx(1.0)
    assert site.adps["u11"] == pytest.approx(0.01)


# ------------- round-six: the emission profile's reference line (F6)


def test_the_reference_wavelength_is_the_largest_la_not_the_first(tmp_path):
    """`Tcomm_2`'s `[la E lo E [lh E] | [lg E] [lo_ref]]...` is an array, and
    the reference says which line `Lam` takes: "the emission profile line with
    the largest `la` value".

    The archive writes a CuKα doublet largest-first, so reading `lo[0]` was
    right there by accident. Written the other way round — legal, and nothing in
    the format forbids it — `lo[0]` is the Kα2 wavelength, a 2.5e-3 Å error that
    moves every d-spacing and raises nothing.
    """
    inp = _inp(tmp_path, "kalpha.inp",
               'lam ymin_on_ymax 0.001\n'
               '  la 0.3395 lo 1.544426 lh 0.5\n'
               '  la 0.6605 lo 1.540598 lh 0.5\n'
               'str\nphase_name "P"\nspace_group "P1"\na 5.0\n'
               'site A1 x 0 y 0 z 0 occ Na+1 1 beq b 0.5\n')
    model = read_topas_inp(inp)
    assert [ln.wavelength for ln in model.emission_lines] == pytest.approx(
        [1.544426, 1.540598])
    assert model.wavelength == pytest.approx(1.540598)


def test_lo_ref_outranks_the_largest_la(tmp_path):
    """"`lo_ref` marks a specific line's `lo` as the one to use as the reference
    wavelength instead" — so a file that marks one has settled the question and
    the area no longer decides."""
    inp = _inp(tmp_path, "loref.inp",
               'lam\n  la 0.6605 lo 1.540598 lh 0.5\n'
               '  la 0.3395 lo 1.544426 lh 0.5 lo_ref\n'
               'str\nphase_name "P"\nspace_group "P1"\na 5.0\n'
               'site A1 x 0 y 0 z 0 occ Na+1 1 beq b 0.5\n')
    assert read_topas_inp(inp).wavelength == pytest.approx(1.544426)


@pytest.mark.parametrize("profile", [
    "la !la1 0.6605 lo !lo1 1.540598",     # named and held
    "la @ 0.6605 lo @ 1.540598",           # refined
    "la 0.6605` lo 1.540598`",             # written back after refining
    "la = 1 - 0.3395;: 0.6605 lo = 1.540598;: 1.540598",   # evaluated tails
])
def test_an_emission_line_reads_in_every_spelling_of_the_one_grammar(
        tmp_path, profile):
    """`la` and `lo` are ordinary parameters, so they take every spelling the
    one grammar admits. The predecessor demanded a *bare number* for `la` and so
    saw none of these: **16 of the 606 archive files** state an emission profile
    and came back `wavelength=None`, which a caller cannot tell from a file that
    states no profile at all."""
    inp = _inp(tmp_path, "spell.inp",
               f'lam\n  {profile} lh 0.5\n'
               'str\nphase_name "P"\nspace_group "P1"\na 5.0\n'
               'site A1 x 0 y 0 z 0 occ Na+1 1 beq b 0.5\n')
    assert read_topas_inp(inp).wavelength == pytest.approx(1.540598)


def test_an_la_inside_a_quoted_path_is_not_an_emission_line(tmp_path):
    """Located on THE masked text, so the `la` in a filename is not a line —
    the same invariant that keeps `site` out of `Out_X_Ycalc("site.xy")`."""
    inp = _inp(tmp_path, "quoted.inp",
               'xdd "C:\\data\\la lo runs\\scan1.xy"\n'
               'str\nphase_name "P"\nspace_group "P1"\na 5.0\n'
               'site A1 x 0 y 0 z 0 occ Na+1 1 beq b 0.5\n')
    model = read_topas_inp(inp)
    assert model.emission_lines == []
    assert model.wavelength is None


# ---- round-six: the scope model has a dataset level (Technical Reference 5.1)


def test_a_phase_carries_the_dataset_it_belongs_to(tmp_path):
    """`[xdd $file ...]...` whose children are `[str | dummy_str]...`: a phase
    is a fact about one pattern, not about the file."""
    inp = _inp(tmp_path, "two.inp",
               'xdd "a.xye"\n'
               'str\nphase_name "A"\nspace_group "P1"\na 4.0\n'
               'site A1 x 0 y 0 z 0 occ Na+1 1 beq b 0.5\n'
               'xdd "b.xye"\n'
               'str\nphase_name "B"\nspace_group "P1"\na 5.0\n'
               'site B1 x 0 y 0 z 0 occ Cl-1 1 beq b 0.5\n')
    model = read_topas_inp(inp)
    assert model.n_datasets == 2
    assert [ph.dataset for ph in model.phases] == [0, 1]


def test_two_datasets_phases_are_not_concatenated_into_one_structure(tmp_path):
    """The measured shape of getting this wrong: the archive's multi-dataset
    files state weight-percent sums of 189, 300, 400 and 600 % — N specimens'
    fractions added together — and every one of them built a `Structure`.

    `io/CLAUDE.md`'s pattern-reader rule one rank up: a multi-range file's
    ranges are scans **selected by** `scan=`, never concatenated. Here the
    selector is `dataset=` and the refusal names it.
    """
    inp = _inp(tmp_path, "twobuild.inp",
               'xdd "a.xye"\n'
               'str\nphase_name "A"\nspace_group "P1"\na 4.0\n'
               'weight_percent wa 100.0\n'
               'site A1 x 0 y 0 z 0 occ Na+1 1 beq b 0.5\n'
               'xdd "b.xye"\n'
               'str\nphase_name "B"\nspace_group "P1"\na 5.0\n'
               'weight_percent wb 100.0\n'
               'site B1 x 0 y 0 z 0 occ Cl-1 1 beq b 0.5\n')
    model = read_topas_inp(inp)
    with pytest.raises(TopasInpError) as exc:
        to_structure(model)
    assert "2 datasets" in str(exc.value)
    assert "dataset=N" in str(exc.value)
    # the selector builds one of them, and only its phases
    assert [p.name for p in to_structure(model, dataset=0).phases] == ["A"]
    assert [p.name for p in to_structure(model, dataset=1).phases] == ["B"]


def test_a_dataset_that_holds_no_phase_is_named_not_silently_empty(tmp_path):
    inp = _inp(tmp_path, "nodata.inp",
               'xdd "a.xye"\n'
               'str\nphase_name "A"\nspace_group "P1"\na 4.0\n'
               'site A1 x 0 y 0 z 0 occ Na+1 1 beq b 0.5\n')
    with pytest.raises(TopasInpError, match="no phase belongs to dataset 4"):
        to_structure(read_topas_inp(inp), dataset=4)


def test_the_runs_own_r_wp_is_the_one_stated_at_top_level(tmp_path):
    """`Tr_wp` hangs off `Ttop` *and* `Txdd`, so a file states the run's own
    figure of merit and one per dataset. Measured on
    `archive file 5`: 4.408 above the `xdd`, 14.188 inside it. The
    first match is the run's only because of where it sits, not because it is
    first."""
    inp = _inp(tmp_path, "fom.inp",
               'r_wp 4.408 gof 1.18\n'
               'xdd "a.xye"\nr_wp 14.188 gof 3.90\n'
               'str\nphase_name "A"\nspace_group "P1"\na 4.0\n'
               'site A1 x 0 y 0 z 0 occ Na+1 1 beq b 0.5\n')
    model = read_topas_inp(inp)
    assert model.r_wp == pytest.approx(4.408)
    assert model.gof == pytest.approx(1.18)
    assert model.r_wp_all == pytest.approx([4.408, 14.188])
    assert model.gof_all == pytest.approx([1.18, 3.90])


def test_a_per_dataset_r_wp_is_never_quoted_as_the_runs_own(tmp_path):
    """Six banks, six `r_wp`, no top-level one — the WISH files' shape. The
    converged r_wp is the reason this format is worth reading, so one of six
    reported as *the* answer is the confident wrong singleton; it is withheld
    and all six are carried."""
    inp = _inp(tmp_path, "banks.inp",
               'xdd "b1.xye"\nr_wp 9.14\n'
               'str\nphase_name "A"\nspace_group "P1"\na 4.0\n'
               'site A1 x 0 y 0 z 0 occ Na+1 1 beq b 0.5\n'
               'xdd "b2.xye"\nr_wp 3.33\n')
    model = read_topas_inp(inp)
    assert model.r_wp is None
    assert model.r_wp_all == pytest.approx([9.14, 3.33])


def test_one_dataset_still_reports_its_r_wp(tmp_path):
    """A file with no top-level statement and exactly one dataset states one
    number, and there is nothing to be ambiguous about."""
    inp = _inp(tmp_path, "one.inp",
               'xdd "a.xye"\nr_wp 7.7\n'
               'str\nphase_name "A"\nspace_group "P1"\na 4.0\n'
               'site A1 x 0 y 0 z 0 occ Na+1 1 beq b 0.5\n')
    assert read_topas_inp(inp).r_wp == pytest.approx(7.7)


@pytest.mark.parametrize("line, expected", [
    ("bkg @ 40 -3 2 -1 0.5", 5),
    ("bkg @ 40 -3 2\n    -1 0.5", 5),
    # what a refinement with errors writes back: each coefficient annotated
    ("bkg @ 40`_0.2 -3`_0.1 2`_0.1 -1`_0.1 0.5`_0.05", 5),
    ("bkg @ 40`_0.2 -3`_0.1 2`_0.1\n    -1`_0.1 0.5`_0.05", 5),
    ("bkg @ 40`_0.2 -3`_0.1 2`_0.1 -1`_0.1 1e-6`_2e-7_LIMIT_MIN_1e-6", 5),
    ("bkg @ 40_0.2 -3_0.1 2_0.1", 3),
])
def test_background_terms_counts_coefficients_not_numbers(
        tmp_path, line, expected):
    """One per coefficient, whatever is attached to it (#652). The annotated
    rows came back 1: the repeated group stopped at the first `_esd`, so every
    written-back file reported a one-term background, and counting numbers
    instead would have reported the esds as terms too. The plain rows are the
    positive arm, unchanged by the fix."""
    inp = _inp(tmp_path, "bkg.inp",
               f'xdd "a.xye"\n{line}\n'
               'str\nphase_name "A"\nspace_group "P1"\na 4.0\n'
               'site A1 x 0 y 0 z 0 occ Na+1 1 beq b 0.5\n')
    assert read_topas_inp(inp).background_terms == expected


# ---- round-six: a name IS the refine flag (Technical Reference 2.1)


@pytest.mark.parametrize("line, expected", [
    # the reference's own three spellings, verbatim from 2.1:
    ("site Zr x 0 y 0 z 0 occ Zr+4 1 beq b1 0.5", True),
    ("site Zr x 0 y 0 z 0 occ Zr+4 1 beq !b1 0.5", False),
    ("site Zr x 0 y 0 z 0 occ Zr+4 1 beq @ 0.5", True),
    ("site Zr x 0 y 0 z 0 occ Zr+4 1 beq @b1 0.5", True),
    # and the fourth, which the reference calls a constant: nothing is claimed
    ("site Zr x 0 y 0 z 0 occ Zr+4 1 beq 0.5", None),
])
def test_a_name_is_itself_the_refine_flag(tmp_path, line, expected):
    """"A parameter is flagged for refinement by giving it a name" — Technical
    Reference 2.1, which then prints exactly these spellings.

    This reader read a name as *no statement*, so `beq b1 0.5` arrived as
    "the file said nothing" and built `vary=False`. **3891 named-but-unflagged
    values across 89 archive files** were reported held when the file said
    free. No sweep could have found it: a wrong `vary` raises nothing, moves no
    parsed number, and only a reader of the specification can see it.

    The bare-value row stays `None` rather than becoming `False`. The reference
    calls it a constant and `rx.Parameter` fixes it either way, but the
    tri-state's caution is worth keeping where the file wrote no flag at all.
    """
    inp = _inp(tmp_path, "flag.inp",
               'str\nphase_name "P"\nspace_group "P1"\na 5.0\n' + line + "\n")
    (phase,) = read_topas_inp(inp).phases
    (site,) = phase.sites
    assert site.vary.get("beq") is expected


def test_a_named_equation_is_a_constraint_not_a_refined_parameter(tmp_path):
    """Section 2.4 makes an equation a *constraint*: a named one is a dependent
    parameter, not an independent refined one, so the name is not the flag
    there. Its write-back backtick still is."""
    inp = _inp(tmp_path, "eqn.inp",
               'str\nphase_name "P"\nspace_group "P1"\n'
               'a lpa = 5.0;\nb lpb = 6.0;: 6.0`\n'
               'site A1 x 0 y 0 z 0 occ Na+1 1 beq b 0.5\n')
    (phase,) = read_topas_inp(inp).phases
    assert phase.vary.get("a") is None      # named equation: no claim
    assert phase.vary.get("b") is True      # written back: it moved


def test_the_named_flag_reaches_the_structure(tmp_path):
    """The point of reading a flag is that a plan inherits it, so the rule has
    to survive the build and not only the model."""
    inp = _inp(tmp_path, "reach.inp",
               'str\nphase_name "P"\nspace_group "P1"\na lpa 5.0\n'
               'scale sc 0.001\n'
               'site A1 x xA 0.25 y 0 z 0 occ Na+1 1 beq !bA 0.5\n')
    (phase,) = to_structure(read_topas_inp(inp)).phases
    # WP-2341 B2: the reader carries the file's flag again
    assert phase.cell.a.vary is None
    # WP-2341 B2: the reader carries the file's flag again
    assert phase.scale.vary is None
    # WP-2341 B2: the reader carries the file's flag again
    assert phase.atoms[0].x.vary is None
    # WP-2341 B2: the reader carries the file's flag again
    assert phase.atoms[0].biso.vary is None


# ---- round-six: the pre-processor decides what the text is (Tech Ref 1.2, 19)


def test_a_conditional_is_a_token_not_a_line(tmp_path):
    """TOPAS is whitespace-insensitive, so a directive is wherever it is
    written. `#else #ifdef X` on one line occurs in **283 of the 606 archive
    files**: a line-anchored resolver saw the `#else`, missed the `#ifdef`, and
    the nested `#endif` then popped the *enclosing* frame — so the dead branch
    and everything after it came back live, with no count moving."""
    inp = _inp(tmp_path, "tok.inp",
               '#define want_b\n'
               'str\nphase_name "P"\nspace_group "P1"\na 5.0\n'
               '#ifndef want_b\n'
               'site DEAD x 0 y 0 z 0 occ Xx 1 beq b 0.5\n'
               '#else #ifdef want_b\n'
               'site LIVE x 0 y 0 z 0 occ Na+1 1 beq b 0.5\n'
               '#endif #endif\n')
    (phase,) = read_topas_inp(inp).phases
    assert [s.label for s in phase.sites] == ["LIVE"]


def test_a_conditional_inside_a_site_line_still_gates_it(tmp_path):
    """`archive file 10` gates a site's `beq` with an
    `#ifdef` written *inside the site line*. A line anchor cannot see it."""
    inp = _inp(tmp_path, "insite.inp",
               'str\nphase_name "P"\nspace_group "P1"\na 5.0\n'
               'site A1 x 0 y 0 z 0 occ Na+1 1 #ifdef pdf beq bad 9.0 #endif\n')
    (phase,) = read_topas_inp(inp).phases
    assert phase.sites[0].beq is None      # `pdf` is not defined: the beq is dead


def test_a_define_and_an_ifdef_agree_on_what_a_symbol_is(tmp_path):
    """`#define ABO3-x_fit` bound `ABO3` under `\\w+` while
    `#ifdef ABO3-x_fit` asked for the whole token — two spellings of one name,
    disagreeing in silence (5 archive files). One charset, both sides."""
    inp = _inp(tmp_path, "sym.inp",
               '#define ABO3-x_fit\n'
               'str\nphase_name "P"\nspace_group "P1"\na 5.0\n'
               '#ifdef ABO3-x_fit\n'
               'site LIVE x 0 y 0 z 0 occ Na+1 1 beq b 0.5\n'
               '#endif\n')
    (phase,) = read_topas_inp(inp).phases
    assert [s.label for s in phase.sites] == ["LIVE"]


def test_a_block_comment_nests(tmp_path):
    """"a block comment is delimited by `/*` and `*/` and **may be nested**" —
    Technical Reference 1.2. A boolean `in_block` ended the outer comment at the
    inner `*/` and read its tail as live input. No archive file nests one, so
    only the specification could close this."""
    text = "a /* outer /* inner */ still comment */ b"
    assert strip_comments(text).split() == ["a", "b"]


@pytest.mark.parametrize("line, needle", [
    ('#ifdef !old_version\nsite X x 0 y 0 z 0 occ Na+1 1\n#endif\n',
     "describes no `!` form"),
    ('#include "other.inc"\n', "pulls text from another file"),
    ('#undef want\n', "un-defines names"),
    ('#delete_macros { LP_Factor }\n', "un-defines names"),
    ('#endif\n', "with no `#ifdef` open"),
    ('#ifdef want\n', "never closed by an `#endif`"),
])
def test_a_directive_this_reader_cannot_evaluate_refuses_by_name(
        tmp_path, line, needle):
    """The reference lists the whole pre-processor in section 19; this reader
    evaluates one family of it. Where it does not, the text it is holding is
    not the text TOPAS parsed, and that is refused as a class rather than
    patched per spelling — which is what five rounds of doing the opposite
    earned."""
    inp = _inp(tmp_path, "pp.inp",
               'str\nphase_name "P"\nspace_group "P1"\na 5.0\n'
               'site A1 x 0 y 0 z 0 occ Na+1 1 beq b 0.5\n' + line)
    with pytest.raises(TopasInpError, match=re.escape(needle)):
        read_topas_inp(inp)


# ---- round-six: a card attaches where it is written (Tech Ref 2.20-2.23, 5.1)


# The `for` loops are expanded (Technical Reference, `for` under
# `TMisc_keywords`: "expands its body once for every existing instance of the
# given object type"). What "existing" means and what `N to M` selects was
# measured on TOPAS v6 as a black box (`tests/data/README.md` § `for` loops);
# every fixture below is a two-dataset synthetic file of that kit's shape.

#: A phase stated nowhere but in a loop body: its cell and its one site.
_LOOP_PHASE = ('    space_group "P m -3 m"\n    a 4.0 b 4.0 c 4.0 al 90 be 90 ga 90\n'
               '    site A1 x 0 y 0 z 0 occ Ni 1 beq 0.5\n')


def test_for_xdds_reaches_every_dataset_above_it(tmp_path):
    """`for xdds { for strs 1 to 1 { … } }` after the datasets — how the
    archive declares a phase once for every bank — puts the body in each
    dataset's first `str`. Before this the file was refused whole."""
    inp = _inp(tmp_path, "forxdds.inp",
               'xdd "a.xy"\n  str phase_name "P1" scale 1\n'
               'xdd "b.xy"\n  str phase_name "P2" scale 2\n'
               'for xdds {\n  for strs 1 to 1 {\n' + _LOOP_PHASE + '  }\n}\n')
    model = read_topas_inp(inp)
    assert [(ph.name, ph.dataset) for ph in model.phases] == [("P1", 0), ("P2", 1)]
    for ph in model.phases:
        assert ph.cell["a"] == pytest.approx(4.0)
        assert [s.label for s in ph.sites] == ["A1"]
    assert [ph.scale for ph in model.phases] == [1.0, 2.0]


@pytest.mark.parametrize("brace", [" {\n", "\n{\n", "\n\n  {\n"])
@pytest.mark.parametrize("tail", ["", '  hkl_Is phase_name "H"\n'])
def test_a_loop_head_may_put_its_brace_on_a_later_line(tmp_path, brace, tail):
    """TOPAS input is free-format, so `for xdds` may end its line and open its
    brace on the next. The head scanner stopped at the newline: it missed the
    outer loop and expanded the inner `for strs` as top-level, into the last
    dataset only. Where a block follows that dataset's `str` (here an
    `hkl_Is`) the outer loop was then left empty and the file read silently
    with one phase (#595 review); without one it was refused under the wrong
    message. Every placement of the brace reads as the same-line form does."""
    pre = "".join(f'xdd "{d}.xy"\n  str phase_name "P{k}" scale {k}\n' + tail
                  for k, d in ((1, "a"), (2, "b")))
    inp = _inp(tmp_path, "fornextline.inp",
               pre + "for xdds" + brace + "  for strs 1 to 1" + brace
               + _LOOP_PHASE + "  }\n}\n")
    model = read_topas_inp(inp)
    assert [(ph.name, ph.dataset) for ph in model.phases] == [("P1", 0), ("P2", 1)]
    for ph in model.phases:
        assert ph.cell["a"] == pytest.approx(4.0)
        assert [s.label for s in ph.sites] == ["A1"]


def test_a_loop_head_the_expansion_does_not_parse_is_refused(tmp_path):
    """`refuse_moved_attachment`'s `_FOR_LOOP` and the expansion's `_FOR_HEAD`
    are two scanners over the same heads; where the first sees a head the
    second does not (here the second reads `for xdds sel1 for strs` as one
    head with a macro range), the file is refused by name rather than half
    expanded."""
    inp = _inp(tmp_path, "forplanted.inp",
               'xdd "a.xy"\n  str phase_name "P1" scale 1\n'
               'for xdds sel1 for strs {\n' + _LOOP_PHASE + '}\n')
    with pytest.raises(TopasInpError,
                       match=r"`for strs` is a pre-processor loop this reader's "
                             r"loop expansion does not parse"):
        read_topas_inp(inp)


def test_a_loop_reaches_only_the_datasets_above_it(tmp_path):
    """Measured: a `for xdds` between two datasets shifted the first only. The
    second phase states its own cell, and the loop's site must not reach it."""
    inp = _inp(tmp_path, "forbetween.inp",
               'xdd "a.xy"\n  str phase_name "P1" scale 1\n'
               'for xdds {\n  for strs {\n' + _LOOP_PHASE + '  }\n}\n'
               'xdd "b.xy"\n  str phase_name "P2" scale 1\n'
               '    space_group "P m -3 m"\n    a 5.0 b 5.0 c 5.0 al 90 be 90 ga 90\n'
               '    site B1 x 0 y 0 z 0 occ Ni 1 beq 0.5\n')
    p1, p2 = read_topas_inp(inp).phases
    assert [s.label for s in p1.sites] == ["A1"]
    assert [s.label for s in p2.sites] == ["B1"]
    assert p2.cell["a"] == pytest.approx(5.0)


def test_a_bare_for_strs_reaches_the_dataset_it_is_written_in(tmp_path):
    """Measured: a `for strs 1 to 1` at the end of the file reached the *last*
    dataset's first `str` and nothing in the dataset above — the range counts
    within one dataset, not over the file."""
    inp = _inp(tmp_path, "forstrs.inp",
               'xdd "a.xy"\n  str phase_name "P1" scale 1\n' + _LOOP_PHASE +
               '  str phase_name "Q1" scale 1\n' + _LOOP_PHASE +
               'xdd "b.xy"\n  str phase_name "P2" scale 1\n' + _LOOP_PHASE +
               '  str phase_name "Q2" scale 1\n' + _LOOP_PHASE +
               'for strs 1 to 1 {\n  site X1 x 0.5 y 0.5 z 0.5 occ O 1 beq 1\n}\n')
    sites = {ph.name: [s.label for s in ph.sites] for ph in read_topas_inp(inp).phases}
    assert sites == {"P1": ["A1"], "Q1": ["A1"], "P2": ["A1", "X1"], "Q2": ["A1"]}


def test_for_xdds_takes_a_range_and_its_own_text_goes_to_each_dataset(tmp_path):
    """`for xdds 2 to 3` is 1-based over the datasets (measured); the body's
    dataset-level text lands at each dataset's head, ahead of its `str`, so it
    is not read as part of a phase."""
    head = 'xdd "{0}.xy"\n  str phase_name "{0}" scale 1\n' + _LOOP_PHASE
    inp = _inp(tmp_path, "forrange.inp",
               "".join(head.format(n) for n in ("D1", "D2", "D3")) +
               'for xdds 2 to 3 {\n  scale_pks = 1;\n'
               '  for strs { site X1 x 0.5 y 0.5 z 0.5 occ O 1 beq 1 }\n}\n')
    model = read_topas_inp(inp)
    assert [len(ph.sites) for ph in model.phases] == [1, 2, 2]
    # `scale_pks` reached datasets 2 and 3 at dataset level, not as a phase card.
    # It is reported there (WP-1911) and belongs to no phase.
    (hit,) = [h for h in model.coverage.reported if "scale_pks" in h.keywords]
    assert hit.phases == ()
    assert [(s.phase, s.dataset) for s in model._found.statements] == [("", 1), ("", 2)]


@pytest.mark.parametrize("text, needle", [
    # TOPAS itself stops on these three (measured: `Error loading sstring_in`)
    ('for xdds {\n  for strs {\n' + _LOOP_PHASE + '  }\n}\n'
     'xdd "a.xy"\n  str phase_name "P1" scale 1\n',
     "above every dataset this reader can see"),
    ('xdd "a.xy"\nfor strs {\n' + _LOOP_PHASE + '}\n',
     "nothing this reader can see to reach"),
    ('xdd "a.xy"\n  str phase_name "P1" scale 1\nfor strs 2 to 3 {\n'
     + _LOOP_PHASE + '}\n', "asks for instances 2 to 3"),
    # what the reader cannot place
    ('xdd "a.xy"\n  str phase_name "P1" scale 1\nfor xdds sel1 {\n'
     + _LOOP_PHASE + '}\n', "selects its instances with `sel1`"),
    ('xdd "a.xy"\n  str phase_name "P1" scale 1\nfor xdds {\n'
     '  for site_recs { beq 1 }\n' + _LOOP_PHASE + '}\n', "a loop this reader"),
    ('xdd "a.xy"\n  str phase_name "P1" scale 1\nfor xdds {\n'
     '  str phase_name "P9"\n' + _LOOP_PHASE + '}\n', "opens a `str` block"),
    ('RAW(a)\nxdd "b.xy"\n  str phase_name "P1" scale 1\nfor xdds {\n'
     '  for strs {\n' + _LOOP_PHASE + '  }\n}\n', "through `RAW`"),
])
def test_a_loop_whose_expansion_is_not_in_the_text_is_refused(tmp_path, text, needle):
    """Each is refused by name: either TOPAS refuses it too, or the instances
    the body reaches are not in the text this reader holds."""
    with pytest.raises(TopasInpError, match=re.escape(needle)):
        read_topas_inp(_inp(tmp_path, "forbad.inp", text))


def test_a_loop_over_another_object_type_is_still_refused(tmp_path):
    """Only `xdds`/`strs` are expanded; `for site_recs { … }` stating content
    this reader reads is refused as before (`refuse_moved_attachment`)."""
    inp = _inp(tmp_path, "forsites.inp",
               'str\nphase_name "A"\nspace_group "P1"\na 4.0\n'
               'site A1 x 0 y 0 z 0 occ Na+1 1 beq b 0.5\n'
               'for site_recs { beq 1 }\n')
    with pytest.raises(TopasInpError, match="pre-processor loop"):
        read_topas_inp(inp)


def test_a_for_loop_over_nothing_this_reader_reads_is_left_alone(tmp_path):
    """Ten archive files loop over output records only. A loop that moves
    nothing this reader would have got wrong is not a reason to refuse a file —
    the refusal is about *attachment*, not about the keyword."""
    inp = _inp(tmp_path, "forout.inp",
               'str\nphase_name "A"\nspace_group "P1"\na 4.0\n'
               'site A1 x 0 y 0 z 0 occ Na+1 1 beq b 0.5\n'
               'for strs { r_bragg 0 }\n')
    (phase,) = read_topas_inp(inp).phases
    assert phase.cell["a"] == pytest.approx(4.0)


def test_a_loop_bearing_on_nothing_is_not_refused_for_its_target(tmp_path):
    """An archive template writes `for strs { Remove_Phase(0.3, 0.5) }` above its
    only `str`, which TOPAS would refuse (no `str` to reach). The body states
    nothing the built model carries, so the reader leaves it as `main` did
    rather than refusing a file over a card it would not have read."""
    inp = _inp(tmp_path, "forremove.inp",
               'xdd "a.xy"\nfor strs { Remove_Phase(0.3, 0.5) }\n'
               'str\nphase_name "A"\nspace_group "P1"\na 4.0\n'
               'site A1 x 0 y 0 z 0 occ Na+1 1 beq b 0.5\n')
    (phase,) = read_topas_inp(inp).phases
    assert phase.cell["a"] == pytest.approx(4.0)


# ---- a time-of-flight dataset is refused by name (issue #193)

#: One constant-wavelength-free bank: what the reference's §19.3.11 macros
#: and §5.2's `pk_xo` make of a dataset, each added to this one at a time.
_BANK_PHASE = ('  str phase_name "P" scale @ 0.001\n'
               '    space_group "P m -3 m"\n    a 4.0 b 4.0 c 4.0 al 90 be 90 ga 90\n'
               '    site A1 x 0 y 0 z 0 occ Ni 1 beq 0.5\n')


@pytest.mark.parametrize("bank, construct", [
    ('TOF_XYE(bank1.xye, 3)\n', "TOF_XYE"),
    ('TOF_GSAS(bank1.gsa, 3)\n', "TOF_GSAS"),
    ('xdd "bank1.xye"\n  TOF_x_axis_calibration(t0, 1, t1, 5000, t2, 0)\n',
     "TOF_x_axis_calibration"),
    ('xdd "bank1.xye"\n  TOF_LAM(0.001)\n', "TOF_LAM"),
    ('xdd "bank1.xye"\n  pk_xo = 1 + 5000 D_spacing;\n', "pk_xo in D_spacing"),
    ('macro tof_axis { pk_xo = t0 + t1 D_spacing; }\n'
     'xdd "bank1.xye"\n  local !t0 1 local !t1 5000\n  tof_axis\n', "tof_axis"),
    ('xdd "bank1.xye"\n  gui_tof_t0 = 1;\n', "gui_tof_*"),
])
def test_a_time_of_flight_dataset_is_refused_by_name(tmp_path, bank, construct):
    """Before this, every one of these read as a constant-wavelength file: the
    phase built, nothing was reported, and the model said `bragg_brentano` — a
    geometry the file never states. On this branch the dataset is recognised
    and read toward a rietx bank (`model.tof_banks`); each of these one-line
    banks states too little to be one (no calibration, width or exponentials),
    so the read names what is missing, and `to_structure` points at
    `topas_tof.to_tof_refinement` rather than building a constant-wavelength
    phase out of a time-of-flight bank's scale."""
    found: list = []
    model = read_topas_inp(_inp(tmp_path, "tof.inp", bank + _BANK_PHASE),
                           diagnostics=found)
    assert model.time_of_flight == {0: (construct,)}
    assert model.geometry is None
    assert model.tof_banks[0].refused
    (refusal,) = [d for d in found if d.code == "TOPAS_FEATURE_REFUSED"]
    assert "time of flight" in refusal.message
    assert refusal.where == ["tof_banks.0"]
    with pytest.raises(TopasInpError, match="to_tof_refinement"):
        to_structure(model)


def test_neutron_data_alone_is_not_time_of_flight(tmp_path):
    """The positive arm: constant-wavelength neutron data states
    `neutron_data` and a `D_spacing` scale too, and must still read and build
    as it did."""
    found: list = []
    model = read_topas_inp(_inp(tmp_path, "cwn.inp",
                                'xdd "a.xy"\n  neutron_data\n  la 1 lo 1.5 lh 0.1\n'
                                '  scale_pks = D_spacing^2;\n' + _BANK_PHASE),
                           diagnostics=found)
    assert model.time_of_flight == {}
    assert model.geometry is None       # the file states none (WP-2369)
    assert not [d for d in found if d.code == "TOPAS_FEATURE_REFUSED"]
    assert len(to_structure(model).phases) == 1


def test_a_mixed_file_builds_its_constant_wavelength_dataset(tmp_path):
    """`TOF_XYE` opens a dataset (§19.3.11, and the reference's macro index
    lists it among the macros stating `xdd`), so a bank's phase is its own
    dataset rather than the X-ray one above it, and `dataset=` selects the one
    that can be built. Without the opener both phases were dataset 0 and the
    X-ray phase's text ran on through the bank's dataset-level cards."""
    inp = _inp(tmp_path, "mixed.inp",
               'xdd "x.xy"\n  la 1 lo 1.540596 lh 0.1\n' + _BANK_PHASE +
               'TOF_XYE(bank1.xye, 3)\n  scale_pks = D_spacing^4;\n' + _BANK_PHASE)
    model = read_topas_inp(inp)
    assert [ph.dataset for ph in model.phases] == [0, 1]
    assert model.n_datasets == 2
    assert model.time_of_flight == {1: ("TOF_XYE",)}
    assert model.geometry is None
    assert not any("scale_pks" in h.keywords for h in model.coverage.reported)
    assert len(to_structure(model, dataset=0).phases) == 1
    with pytest.raises(TopasInpError, match="to_tof_refinement"):
        to_structure(model, dataset=1)


def test_a_loop_can_make_a_dataset_time_of_flight(tmp_path):
    """The expansion runs first, so a time-of-flight card stated once for every
    dataset in a `for xdds` reaches each of them — the archive's shape."""
    inp = _inp(tmp_path, "toffor.inp",
               'xdd "b1.xye"\n' + _BANK_PHASE + 'xdd "b2.xye"\n' + _BANK_PHASE +
               'for xdds {\n  TOF_LAM(0.001)\n}\n')
    assert read_topas_inp(inp).time_of_flight == {0: ("TOF_LAM",), 1: ("TOF_LAM",)}


def test_load_of_a_keyword_this_reader_reads_is_refused(tmp_path):
    """`load { }` "allows keywords of the same type to be entered once instead
    of repeated", so the brace body is a list of that keyword's values. This
    reader reads a keyword where it is written and would take one and drop the
    rest. The five spellings the archive actually uses — `load out_record`,
    `hkl_m_d_th2`, `sh_Cij_prm`, `xo`, `index_th2` — load none it reads, which
    is why 276 files carry a `load` and none of them refuses."""
    inp = _inp(tmp_path, "load.inp",
               'str\nphase_name "A"\nspace_group "P1"\na 4.0\n'
               'load site { A1 0 0 0  A2 0.5 0.5 0.5 }\n')
    with pytest.raises(TopasInpError, match=re.escape("`load site`")):
        read_topas_inp(inp)


def test_a_load_this_reader_does_not_read_is_left_alone(tmp_path):
    inp = _inp(tmp_path, "loadok.inp",
               'str\nphase_name "A"\nspace_group "P1"\na 4.0\n'
               'site A1 x 0 y 0 z 0 occ Na+1 1 beq b 0.5\n'
               'load out_record { out_eqn = Get(r_wp); out_fmt "%11.5f" }\n')
    assert read_topas_inp(inp).phases[0].cell["a"] == pytest.approx(4.0)


# ---------------------------------------------- the coverage registry (WP-1118)

#: A phase with nothing in it but what this reader builds. Every coverage test
#: below adds one construct to this, so what fires is attributable to the line
#: that was added rather than to the fixture.
_PLAIN = ('str\nphase_name "P"\nspace_group "P 1"\n'
          'a 5.0 b 6.0 c 7.0 al 90 be 90 ga 90\nscale @ 0.001\n'
          'site A1 x 0 y 0 z 0 occ Ca+2 1 beq 0.5\n')


def test_every_phase_scope_keyword_has_exactly_one_stance():
    """The completeness oracle, and the reason the registry is a mechanism
    rather than a list.

    A construct with no stance is one that is dropped in silence, which is the
    single shape all nine review rounds of this reader found. Partitioned both
    ways: a keyword in the scope without a stance fails, and a stance naming a
    keyword outside the scope fails — so support for a new construct is a row
    that moves, and the test says whether anything was left behind.
    """
    seen: dict[str, str] = {}
    for feat in coverage.FEATURES:
        assert feat.keywords or feat.macros, (
            f"{feat.name} declares neither a keyword nor a macro")
        assert feat.stance in coverage.Stance
        for kw in feat.keywords:
            assert kw not in seen, (
                f"{kw!r} is claimed by both {seen[kw]!r} and {feat.name!r}; a "
                f"keyword has one stance or the stance is not a fact about it")
            seen[kw] = feat.name
    assert set(seen) == set(coverage.PHASE_SCOPE)
    # A refusal has to say what building without it would misrepresent, and a
    # report what the caller loses. An unargued refusal is a rule nobody can
    # check against a file.
    for feat in coverage.FEATURES:
        if feat.stance in (coverage.Stance.REFUSED, coverage.Stance.REPORTED):
            assert feat.why, f"{feat.name} takes a stance without an argument"
        # and a dropped construct says whether losing it is warned of
        assert (feat.changes_numbers is not None) == (
            feat.stance is coverage.Stance.REPORTED), feat.name


def test_scanned_is_exactly_the_stances_that_produce_an_outcome():
    """`READ` and `IGNORED` cost a scan and answer nothing, and several of them
    are one character long. The registry still carries them because the oracle
    above is the whole scope."""
    assert coverage.SCANNED == {
        kw for feat in coverage.FEATURES
        if feat.stance in (coverage.Stance.REPORTED, coverage.Stance.REFUSED)
        for kw in feat.keywords}
    assert not coverage.SCANNED.intersection({"a", "b", "c", "x", "y", "z"})


def test_a_file_this_reader_fully_understands_reports_nothing(tmp_path):
    """The silence has an argument behind it, which is what the registry is for:
    every construct in this file is `READ`."""
    diags = []
    model = read_topas_inp(_inp(tmp_path, "plain.inp", _PLAIN), diagnostics=diags)
    assert model.coverage.partial is False
    assert model.coverage.reported == () and model.coverage.refused == ()
    assert [d.code for d in diags] == ["TOPAS_SPECIES_NORMALISED"]


def test_a_construct_the_import_drops_is_named_as_a_partial_import(tmp_path):
    """`REPORTED`: the structure built is right as far as it goes, and the
    coverage says how far. It still builds — a dropped peak shape does not make
    the atoms wrong. A dropped scale modifier changes a number the file states,
    so that one is warned of as well (WP-2004)."""
    inp = _inp(tmp_path, "profile.inp",
               _PLAIN + "lor_fwhm = 0.1;\npush_peak 0.01\nscale_pks = 2;\n")
    diags = []
    model = read_topas_inp(inp, diagnostics=diags)
    assert model.coverage.partial is True
    hit, scale = model.coverage.reported
    assert hit.feature.name == "peak profile"
    assert hit.keywords == ("lor_fwhm", "push_peak")
    assert hit.phases == ("P",)
    assert scale.feature.name == "phase scaling"
    (report,) = [d for d in diags if d.code == "TOPAS_FEATURES_NOT_IMPORTED"]
    assert "phase scaling" in report.message and "scale_pks" in report.message
    assert report.where == ["coverage.reported.phase scaling"]
    # The keywords named are the ones the file wrote, not the feature's whole
    # list: a message naming every modifier TOPAS has is one nobody reads.
    assert "auto_scale" not in report.message and "lor_fwhm" not in report.message
    assert to_structure(model).phases[0].cell.a.value == pytest.approx(5.0)


@pytest.mark.parametrize("line, feature_name", [
    ("rigid\n   point_for_site A1 ux 0 uy 0 uz 0\n   rotate @ 0 qx 1\n",
     "rigid body"),
    ('occ_merge "A1" occ_merge_radius 0.5\n', "merged occupancies"),
    ("generate_stack_sequences { number_of_sequences 20 }\n", "stacking faults"),
])
def test_a_construct_whose_absence_would_misrepresent_the_file_refuses(
        tmp_path, line, feature_name):
    """`REFUSED`, and refused at *build* rather than at read.

    The split is the skipped-block one: the model is an honest account of the
    text either way, so reading it is how a caller finds out what the file
    states; `to_structure` is where a claim about a refinement is made, and that
    is where a claim this reader cannot support has to stop.
    """
    inp = _inp(tmp_path, "refused.inp", _PLAIN + line)
    diags = []
    model = read_topas_inp(inp, diagnostics=diags)          # reads
    (hit,) = model.coverage.refused
    assert hit.feature.name == feature_name
    assert model.phases[0].cell["a"] == pytest.approx(5.0)  # and states the cell
    assert [d.code for d in diags].count("TOPAS_FEATURE_REFUSED") == 1
    with pytest.raises(TopasInpError, match=re.escape(feature_name)) as exc:
        to_structure(model)
    # The refusal carries its argument, not just its verdict.
    assert hit.feature.why[:40] in str(exc.value)


def test_a_refused_construct_in_another_dataset_does_not_block_this_one(
        tmp_path):
    """Filtered to the phases actually being built, so `dataset=` selecting the
    specimen without the rigid body builds — the same discrimination
    `to_structure` already makes about which phases are one specimen's."""
    two = ('xdd "a.xy"\n' + _PLAIN
           + 'xdd "b.xy"\nstr\nphase_name "Q"\nspace_group "P 1"\n'
             "a 8.0 b 8.0 c 8.0 al 90 be 90 ga 90\n"
             "site B1 x 0 y 0 z 0 occ Na+1 1 beq 0.5\n"
             "rigid\n   point_for_site B1 ux 0 uy 0 uz 0\n")
    model = read_topas_inp(_inp(tmp_path, "two.inp", two))
    (hit,) = model.coverage.refused
    assert hit.phases == ("Q",)
    assert to_structure(model, dataset=0).phases[0].name == "P"
    with pytest.raises(TopasInpError, match="rigid body"):
        to_structure(model, dataset=1)


def test_the_coverage_scan_reads_the_mask_and_not_the_text(tmp_path):
    """A `rotate` inside a quoted path is a path, and `prm hat 0.1` names a
    parameter. The scan is the reader's for exactly this reason — the mask is
    what makes a token scan safe, and the registry does not own it."""
    inp = _inp(tmp_path, "masked.inp",
               _PLAIN + 'out "C:\\data\\rotate\\run1.txt"\nprm hat 0.1\n')
    model = read_topas_inp(inp)
    assert model.coverage.partial is False


def test_coverage_is_on_the_model_without_a_diagnostics_list(tmp_path):
    """A fact about the answer does not depend on the caller having asked for
    messages — `skipped_blocks`' rule, and for the same reason."""
    inp = _inp(tmp_path, "nochannel.inp", _PLAIN + "lor_fwhm = 0.1;\n")
    assert read_topas_inp(inp).coverage.partial is True


# ------------------------------------------ library macros (#649)


def test_every_macro_has_one_stance_and_is_no_keyword_or_read_macro():
    """The macro arm's oracle. A macro name claimed by two rows has no single
    stance; one that is also a keyword would be scanned twice on two views of
    the text; and one the reader *reads* (a cell, emission or axis macro,
    `STR`, `Get`, `Radius`) must never be reported as dropped."""
    from rietx.io.projects import topas as T

    seen: dict[str, str] = {}
    for feat in coverage.FEATURES:
        for name in feat.macros:
            assert name not in seen, f"{name!r}: {seen[name]!r} and {feat.name!r}"
            seen[name] = feat.name
    assert set(seen) == set(coverage.MACROS)
    assert not coverage.MACROS & coverage.PHASE_SCOPE
    read = (set(T._CELL_MACROS) | set(T._UNDEFINED_CELL_MACROS)
            | set(T._READ_MACROS) | set(T._DATA_FILE_MACROS) | {"Get"})
    assert {"A1", "A2", "A3", "STR", "Radius", "LP_Factor"} <= read
    assert not coverage.MACROS & read
    assert not [m for m in coverage.MACROS if re.fullmatch(r"\w+Ka\d?", m)]
    # Report-only: every macro row says what a caller loses.
    for feat in coverage.FEATURES:
        if feat.macros:
            assert feat.stance is coverage.Stance.REPORTED and feat.why


_XDD = 'xdd "a.xy"\n  bkg @ 10 0 0\n'


@pytest.mark.parametrize("line, where, feature_name", [
    ("PV_Peak_Type(@, 0.1, @, 0, @, 0, @, 0.5, @, 0, @, 0)", "str", "peak profile"),
    ("PVII_Peak_Type(@, 0.1, @, 0, @, 0, @, 1.5, @, 0, @, 0)", "str", "peak profile"),
    ("TCHZ_Peak_Type(@, 0, @, 0, @, 0.01, @, 0, @, 0.05, @, 0)", "str", "peak profile"),
    ("Simple_Axial_Model(@, 5)", "xdd", "peak profile"),
    ("CS_L(csl, 150)", "str", "size and strain broadening"),
    ("Crystallite_Size(@, 150)", "str", "size and strain broadening"),
    ("Microstrain(@, 0.2)", "str", "size and strain broadening"),
    ("LVol_FWHM_CS_G_L(1, 80, 0.89, 70, csg, 200, csl, 300)", "str",
     "size and strain broadening"),
    ("e0_from_Strain(0.002, sg, 0, sl, 0.1)", "str", "size and strain broadening"),
    ("Preferred_Orientation(@, 0.9, , 1 1 1)", "str", "preferred orientation"),
    ("PO_Spherical_Harmonics(sh, 4)", "str", "preferred orientation"),
    ("Zero_Error(@, 0.01)", "xdd", "2θ corrections"),
    ("Specimen_Displacement(@, 0.05)", "xdd", "2θ corrections"),
    ("SD(@, 0.05)", "xdd", "2θ corrections"),
    ("Absorption(@, 50)", "xdd", "specimen corrections"),
    # the first holds the intensity factor and the peak shape (WP-2424)
    ("Variable_Divergence(c, 15)", "xdd", "automatic divergence slit"),
    ("Variable_Divergence_Intensity(c)", "xdd", "automatic divergence slit"),
    ("Variable_Divergence_Shape(c, 15)", "xdd", "peak profile"),
    # WP-1530: the reference's §22.1 macros that had no row and read as unread.
    ("CuKa4_Holzer(0.0001)", "xdd", "emission profile"),
    ("CuKb4_Holzer(0.0001)", "xdd", "emission profile"),
    ("MVW(0, 0, 0)", "str", "cell mass, volume and weight percent"),
    ("Distance_Restrain(A1 A1, 2.0, 2.0, 0.1, 1)", "str",
     "restraints and penalties"),
    ("Cylindrical_I_Correction(0.5)", "xdd", "specimen corrections"),
])
def test_a_library_macro_is_named_as_a_partial_import(
        tmp_path, line, where, feature_name):
    """Every row came back `coverage.partial == False` with no diagnostic: the
    keyword mask blanks a macro call, name and all, and the scan read only
    phase chunks (#649). A macro inside the phase is attributed to it; one at
    dataset level to none."""
    text = (_XDD + line + "\n" + _PLAIN if where == "xdd"
            else _XDD + _PLAIN + line + "\n")
    diags = []
    model = read_topas_inp(_inp(tmp_path, "macro.inp", text), diagnostics=diags)
    assert model.coverage.partial is True
    (hit,) = model.coverage.reported
    assert hit.feature.name == feature_name
    name = line.split("(")[0]
    assert hit.keywords == (name,)
    assert hit.phases == (("P",) if where == "str" else ())
    reports = [d for d in diags if d.code == "TOPAS_FEATURES_NOT_IMPORTED"]
    assert [name in d.message for d in reports] == (
        [True] if hit.feature.changes_numbers else [])
    # Reported, never refused: the structure still builds.
    assert to_structure(model).phases[0].cell.a.value == pytest.approx(5.0)


def test_a_bare_harmonics_series_is_not_reported_as_a_texture(tmp_path):
    """`spherical_harmonics_hkl` alone defines a function an equation may use for
    broadening, as the Technical Reference's clay.inp does (§20.17.1), so the
    report does not call it a texture (WP-1960)."""
    text = (_XDD + _PLAIN + "spherical_harmonics_hkl sh\n  sh_order 8\n"
            "exp_conv_const = (sh-1) Tan(Th);\n")
    model = read_topas_inp(_inp(tmp_path, "series.inp", text))
    (hit,) = [h for h in model.coverage.reported
              if "spherical_harmonics_hkl" in h.keywords]
    assert hit.feature.name == "spherical-harmonics series"
    assert "texture is dropped" not in hit.feature.why


def test_a_macro_name_that_is_not_an_invocation_is_not_reported(tmp_path):
    """The positive arm of the invocation rule. A name in a quoted path, a
    parameter declared with a short form's name and an equation reading it are
    not calls, so the file below is the plain one and reports nothing."""
    text = (_XDD + 'out "C:\\runs\\Zero_Error(1).txt"\n'
            + _PLAIN + "prm SD 0.1\nprm CS 2.0\nscale_pks = SD CS;\n")
    model = read_topas_inp(_inp(tmp_path, "nocall.inp", text))
    assert not [h for h in model.coverage.reported
                if set(h.keywords) & coverage.MACROS]


def test_a_macro_in_a_loop_left_where_it_is_written_is_still_reported(
        tmp_path):
    """A `for` body stating only macros does not make the loop expand, so a
    loop TOPAS could not have reached is not a refusal it would earn — and the
    macro is still met by the file-wide scan, unattributed."""
    text = _XDD + "for strs { CS_L(@, 100) }\n" + _PLAIN
    model = read_topas_inp(_inp(tmp_path, "loopmacro.inp", text))
    (hit,) = model.coverage.reported
    assert hit.feature.name == "size and strain broadening"
    assert model.phases[0].cell["a"] == pytest.approx(5.0)


# ------------------------------------- a cell edge coupled through a parameter


def _cell_of(tmp_path, name, head, cell, sg="P 1"):
    inp = _inp(tmp_path, name,
               f'{head}\nstr\nphase_name "P"\nspace_group "{sg}"\n{cell}\n'
               "site A1 x 0 y 0 z 0 occ Ca+2 1 beq 0.5\n")
    diags = []
    return read_topas_inp(inp, diagnostics=diags).phases[0], diags


def test_a_cell_edge_resolved_through_a_parameter_inherits_its_refine_flag(
        tmp_path):
    """The file refines `edge`, so it refines the edge that names it.

    Reading only the number made `prm edge @ 5.0` and `prm !edge 5.0` produce
    byte-identical models with every edge held — a Structure saying "this cell
    was not refined" about a fit that refined it. Technical Reference 2.2 is
    what settles the bare form: `prm b1 0.2` declares a parameter that will be
    refined, and `prm !b1 0.2` is the held one.
    """
    for head, expected in (("prm edge @ 5.0", True),
                           ("prm edge 5.0", True),
                           ("prm !edge 5.0", None)):
        phase, _ = _cell_of(tmp_path, "inherit.inp", head,
                            "a = edge;\n   b 6.0\n   c @ 7.0")
        assert phase.cell["a"] == pytest.approx(5.0)
        assert phase.vary.get("a") is expected, head


@pytest.mark.parametrize("edge", ["edge", "1 edge", "1edge"])
def test_two_edges_naming_one_parameter_report_the_dropped_coupling(tmp_path, edge):
    """The format's *other* coupled-edge idiom. `Get(a)` was reported and this
    was not, though the loss is identical: the value is copied, the tie is not,
    and the two edges are independent in the built model. A name that follows
    its factor with no space is the same name."""
    phase, diags = _cell_of(tmp_path, "shared.inp", "prm edge @ 5.0",
                            f"a = {edge};\n   b = {edge};\n   c @ 7.0")
    assert phase.cell["a"] == phase.cell["b"] == pytest.approx(5.0)
    assert phase.vary["a"] is True and phase.vary["b"] is True
    (drop,) = [d for d in diags if d.code == "TOPAS_CELL_COUPLING_DROPPED"]
    assert "parameter edge" in drop.message and drop.where == ["phases.P.cell.b"]


def test_the_shared_parameter_coupling_stays_silent_where_symmetry_ties_it(
        tmp_path):
    """The same discrimination the `Get` arm already makes, reached by the
    second route: under `P 4/m m m` rietx ties b to a itself, so the built model
    states what the file stated and there is nothing to report. The inherited
    refine flag is absorbed by the tie rather than making a second free
    column."""
    phase, diags = _cell_of(tmp_path, "tied.inp", "prm edge @ 5.0",
                            "a = edge;\n   b = edge;\n   c @ 7.0",
                            sg="P 4/m m m")
    assert not [d for d in diags if d.code == "TOPAS_CELL_COUPLING_DROPPED"]
    assert phase.vary["a"] is True and phase.vary["b"] is True


def test_one_edge_from_a_parameter_is_not_a_coupling(tmp_path):
    """A coupling is two keys reaching one parameter. One key reaching one
    parameter is an ordinary equation, and reporting it would be the noise that
    makes a real report unreadable."""
    _, diags = _cell_of(tmp_path, "single.inp", "prm edge @ 5.0",
                        "a = edge;\n   b 6.0\n   c @ 7.0")
    assert not [d for d in diags if d.code == "TOPAS_CELL_COUPLING_DROPPED"]


def test_the_get_arm_is_unchanged(tmp_path):
    """`b = Get(a);` still copies `a`'s value, still leaves `b` without a flag
    of its own, and still reports. The two idioms differ in what carries the
    refinement — under `Get` it lives on `a`, which is a cell key and stays
    free; under a shared parameter it lives on a name the phase has no room
    for, which is why only that one inherits."""
    phase, diags = _cell_of(tmp_path, "get.inp", "",
                            "a @ 5.0\n   b = Get(a);\n   c @ 7.0")
    assert phase.cell["b"] == pytest.approx(5.0)
    assert phase.vary.get("b") is None
    (drop,) = [d for d in diags if d.code == "TOPAS_CELL_COUPLING_DROPPED"]
    assert "Get(a)" in drop.message


# ------------------------- the origin the file did not state (issue #101)

_SPINEL_INP = """
xdd "spinel.xy"
   str
      phase_name "spinel"
      space_group "{symbol}"
      a  8.0806  b  8.0806  c  8.0806  al 90 be 90 ga 90
      site Mg x 0.125  y 0.125  z 0.125  occ Mg 1 beq 0.5
      site Al x 0.5    y 0.5    z 0.5    occ Al 1 beq 0.5
      site O  x 0.2624 y 0.2624 z 0.2624 occ O  1 beq 0.5
      scale 0.0001
"""


def test_a_bare_two_setting_symbol_is_reported_at_read(tmp_path):
    """TOPAS's trailing ``Z`` says which origin; a bare symbol says nothing.

    `.inp` carries no operator list, so nothing in the file can settle it and
    the reader reports the assumption rather than making it silently — the
    composition being the discriminator (issue #101, issue #217).
    """
    path = _inp(tmp_path, "bare.inp", _SPINEL_INP.format(symbol="Fd-3m"))
    diagnostics: list = []
    model = read_topas_inp(path, diagnostics=diagnostics)
    assert model.phases[0].space_group == "Fd-3m"
    found = [d for d in diagnostics
             if d.code == "SPACE_GROUP_SETTING_ASSUMED"]
    assert len(found) == 1
    # by phase name, which is how this reader addresses a phase in every
    # other row it writes, `TOPAS_ORIGIN_TRANSLATED` included
    assert found[0].where == ["phases.spinel.space_group"]
    assert "F d -3 m:1 → Al8 Mg16 O32" in found[0].message
    assert "F d -3 m:2 → Al16 Mg8 O32" in found[0].message


def test_the_suffix_that_states_the_origin_is_translated_not_assumed(tmp_path):
    """``Fd-3mZ`` is TOPAS saying ``:2``, so the file settled it and the
    assumption report must not also fire."""
    path = _inp(tmp_path, "suffixed.inp", _SPINEL_INP.format(symbol="Fd-3mZ"))
    diagnostics: list = []
    model = read_topas_inp(path, diagnostics=diagnostics)
    assert model.phases[0].space_group == "Fd-3m:2"
    codes = [d.code for d in diagnostics]
    assert "TOPAS_ORIGIN_TRANSLATED" in codes
    assert "SPACE_GROUP_SETTING_ASSUMED" not in codes


def test_a_symbol_the_tables_hold_once_says_nothing(tmp_path):
    path = _inp(tmp_path, "single.inp", _SPINEL_INP.format(symbol="Pnma"))
    diagnostics: list = []
    read_topas_inp(path, diagnostics=diagnostics)
    assert [d for d in diagnostics if "SETTING" in d.code] == []


# --------------------------------------------------- the writer (WP-1118, #148)
#
# `from_structure` is the inverse of `to_structure`, so its test is a round
# trip through the *reader* this module already carries — the cheapest
# adversarial test a writer can get, and the WP's own acceptance for it. Every
# `Structure` below is built by hand rather than loaded from a fixture, since
# nothing here needs a `.inp` at all until the writer produces one.


def _cubic_al(*, a_vary=True, biso_vary=True):
    cell = rx.Cell.cubic(4.0495, vary=a_vary)
    atom = rx.Atom(
        label="Al1", species="Al",
        x=rx.Parameter(value=0.0, vary=False), y=rx.Parameter(value=0.0, vary=False),
        z=rx.Parameter(value=0.0, vary=False), occ=rx.Parameter(value=1.0, vary=False),
        biso=rx.Parameter(value=0.55, vary=biso_vary, min=0.0, max=25.0, unit="A^2"))
    phase = rx.Phase(name="Al", space_group="Fm-3m", cell=cell, atoms=[atom],
                     scale=rx.Parameter(value=0.0123, vary=True, min=0.0))
    return rx.Structure(phases=[phase])


def _assert_parameter_equal(a: rx.Parameter, b: rx.Parameter):
    assert a.value == b.value
    # WP-2341 B2: the reader carries the file's flag again
    assert b.vary is None


def test_write_topas_inp_round_trips_cell_atoms_and_refine_flags(tmp_path):
    """A structure exported and re-imported is the same structure — values
    exactly (``repr`` is the shortest decimal that reads back to the same
    double) and every ``vary`` flag (the payload, per this reader's own
    headline claim)."""
    cell = rx.Cell(a=rx.Parameter(value=8.123, vary=True),
                   b=rx.Parameter(value=5.234, vary=False),
                   c=rx.Parameter(value=9.345, vary=True),
                   alpha=rx.Parameter(value=90.0, vary=False),
                   beta=rx.Parameter(value=105.41, vary=True),
                   gamma=rx.Parameter(value=90.0, vary=False))
    fe = rx.Atom(label="Fe1", species="Fe3+",
                 x=rx.Parameter(value=-0.123, vary=True),
                 y=rx.Parameter(value=0.25, vary=False),
                 z=rx.Parameter(value=0.04512345678, vary=True),
                 occ=rx.Parameter(value=0.75, vary=True),
                 biso=rx.Parameter(value=0.9123456789, vary=True,
                                   min=0.0, max=25.0, unit="A^2"))
    phase = rx.Phase(name="Fe phase", space_group="P21/c", cell=cell,
                     atoms=[fe], scale=rx.Parameter(value=1.5e-5, vary=True, min=0.0))
    structure = rx.Structure(phases=[phase, _cubic_al().phases[0]])

    out = tmp_path / "round_trip.inp"
    rx.write_topas_inp(structure, out)
    back = to_structure(read_topas_inp(out))

    assert len(back.phases) == 2
    for orig, built in zip(structure.phases, back.phases):
        assert built.name == orig.name
        assert (get_spacegroup(built.space_group).xhm()
               == get_spacegroup(orig.space_group).xhm())
        for key in ("a", "b", "c", "alpha", "beta", "gamma"):
            want = getattr(orig.cell, key)
            if orig.name == "Al" and key in ("b", "c"):
                # a cubic b and c follow a (#1853): written under a's name,
                # which the reader reads as free
                want = want.model_copy(update={"vary": True})
            _assert_parameter_equal(want, getattr(built.cell, key))
        _assert_parameter_equal(orig.scale, built.scale)
        assert len(built.atoms) == len(orig.atoms)
        for oa, ba in zip(orig.atoms, built.atoms):
            assert ba.label == oa.label
            assert ba.species == oa.species
            for key in ("x", "y", "z", "occ", "biso"):
                _assert_parameter_equal(getattr(oa, key), getattr(ba, key))


def test_write_topas_inp_round_trips_anisotropic_adps(tmp_path):
    """A stated tensor comes back the same tensor, each component's own
    ``vary`` intact, and ``biso`` — the schema's inert record for an
    anisotropic site — written held and read back as nobody's fix, whatever
    the source structure gave it."""
    cell = rx.Cell.cubic(5.62)
    na = rx.Atom(
        label="Na1", species="Na1+",
        x=rx.Parameter(value=0.0, vary=False), y=rx.Parameter(value=0.0, vary=False),
        z=rx.Parameter(value=0.0, vary=False), occ=rx.Parameter(value=1.0, vary=False),
        biso=rx.Parameter(value=1.026, vary=False, min=0.0, max=25.0, unit="A^2"),
        aniso=rx.AnisoU(
            u11=rx.Parameter(value=0.013, vary=True, unit="A^2"),
            u22=rx.Parameter(value=0.013, vary=False, unit="A^2"),
            u33=rx.Parameter(value=0.013, vary=False, unit="A^2"),
            u12=rx.Parameter(value=0.0007, vary=True, unit="A^2"),
            u13=rx.Parameter(value=0.0, vary=False, unit="A^2"),
            u23=rx.Parameter(value=0.0, vary=False, unit="A^2")))
    # P1, so the site symmetry allows the stated U12 and leaves each component
    # its own parameter; under Fm-3m the table refuses this tensor (#1853)
    phase = rx.Phase(name="NaCl", space_group="P1", cell=cell, atoms=[na],
                     scale=rx.Parameter(value=1e-3, vary=True, min=0.0))
    structure = rx.Structure(phases=[phase])

    out = tmp_path / "aniso.inp"
    write_topas_inp(structure, out)
    back = to_structure(read_topas_inp(out), aniso=True)

    ba = back.phases[0].atoms[0]
    assert ba.aniso is not None
    for key in ("u11", "u22", "u33", "u12", "u13", "u23"):
        _assert_parameter_equal(getattr(na.aniso, key), getattr(ba.aniso, key))
    assert ba.biso.value == na.biso.value
    assert "beq !" in out.read_text(encoding="utf-8")
    assert ba.biso.vary is None


def test_write_topas_inp_writes_ions_sign_first(tmp_path):
    """Issue #550: `occ Zr4+` and `occ O2-` stop TOPAS, so the file carries
    `Zr+4` and `O-2`. The token is pinned, not only the round trip, because
    the reader accepts both orders and a round trip passes either way."""
    def held(value):
        return rx.Parameter(value=value, vary=False)

    atoms = [rx.Atom(label=label, species=species, x=held(x), y=held(x), z=held(x),
                     occ=held(1.0), biso=held(0.5))
             for label, species, x in (("Zr1", "Zr4+", 0.0), ("O1", "O2-", 0.25))]
    phase = rx.Phase(name="ZrO2", space_group="Fm-3m", cell=rx.Cell.cubic(5.07),
                     atoms=atoms, scale=rx.Parameter(value=1e-3, vary=True, min=0.0))
    out = tmp_path / "zro2.inp"
    write_topas_inp(rx.Structure(phases=[phase]), out)

    text = out.read_text(encoding="utf-8")
    assert "occ Zr+4 " in text and "occ O-2 " in text
    assert "Zr4+" not in text and "O2-" not in text
    back = to_structure(read_topas_inp(out))
    assert [a.species for a in back.phases[0].atoms] == ["Zr4+", "O2-"]


def test_write_topas_inp_writes_an_untabulated_ion_as_its_neutral_atom(tmp_path):
    """WP-1527: rietx's table has no Al1+, so it computes neutral Al for
    `Al+`, and the file states that atom and names the label."""
    phase = _cubic_al().phases[0]
    phase = phase.model_copy(update={"atoms": [
        phase.atoms[0].model_copy(update={"species": "Al+"})]})
    diagnostics: list = []
    out = tmp_path / "al.inp"
    write_topas_inp(rx.Structure(phases=[phase]), out, diagnostics=diagnostics)
    assert "occ Al " in out.read_text(encoding="utf-8")
    (row,) = [d for d in diagnostics
              if d.code == "TOPAS_SPECIES_WRITTEN_NEUTRAL"]
    # f0(Al, 0) is 12.9986 electrons against the ion's 12
    assert row.level == "info" and row.value == pytest.approx(0.0832, abs=1e-4)


def test_write_topas_inp_writes_the_resolved_setting_not_the_bare_symbol(tmp_path):
    """`Fd-3m` is one of the 40 symbols the tables hold in two settings
    (issue #101); the writer must emit ``get_spacegroup(...).xhm()`` rather
    than the phase's own stored spelling, so a setting this build already
    resolved is not laundered back into an ambiguous symbol on export — the
    obligation this WP's own file banks against the writers task."""
    resolved = get_spacegroup("Fd-3m").xhm()
    assert ":" in resolved     # this symbol *is* one of the ambiguous ones
    cell = rx.Cell.cubic(8.0806)
    atom = rx.Atom(label="Mg1", species="Mg",
                   x=rx.Parameter(value=0.125), y=rx.Parameter(value=0.125),
                   z=rx.Parameter(value=0.125))
    phase = rx.Phase(name="spinel", space_group=resolved, cell=cell, atoms=[atom])
    structure = rx.Structure(phases=[phase])

    out = tmp_path / "spinel.inp"
    write_topas_inp(structure, out)
    text = out.read_text(encoding="utf-8")
    assert 'space_group "Fd-3mS"' in text   # origin choice 1, in TOPAS's own spelling

    diagnostics: list = []
    model = read_topas_inp(out, diagnostics=diagnostics)
    # already-resolved on the way out, so the way back in states nothing to
    # assume: the `S` suffix is read as `:1` and the assumption diagnostic
    # never fires on a phase that was never ambiguous to begin with.
    assert get_spacegroup(model.phases[0].space_group).xhm() == resolved
    assert [d for d in diagnostics if "SETTING" in d.code] == []


def test_write_topas_inp_refuses_a_phase_name_with_a_double_quote(tmp_path):
    """A quote in the name would close ``phase_name "..."`` early and hand the
    rest of the line to the reader as garbage — refused naming the phase,
    never written and left for the reader to mis-parse."""
    structure = _cubic_al()
    structure.phases[0].name = 'Weird"Name'
    with pytest.raises(ValueError, match="double quote"):
        from_structure(structure)


def test_write_topas_inp_refuses_a_label_or_species_with_whitespace(tmp_path):
    """A `site` line is space-separated, so an embedded space in the label or
    species would be read back as an extra, silently dropped token."""
    structure = _cubic_al()
    structure.phases[0].atoms[0].label = "Al 1"
    # every label is refused before the writer reads it (WP-2140)
    with pytest.raises(ValueError, match="holds ' '"):
        from_structure(structure)
    structure = _cubic_al()
    structure.phases[0].atoms[0].species = "Al 3+"
    with pytest.raises(ValueError, match="whitespace"):
        from_structure(structure)


def test_write_topas_inp_writes_a_negative_biso_that_reads_back(tmp_path):
    """TOPAS stores a negative beq and the reader now keeps one, so the
    writer writes it rather than refusing (PR #663)."""
    atom = rx.Atom(label="Al1", species="Al", x=rx.Parameter(value=0.0),
                   y=rx.Parameter(value=0.0), z=rx.Parameter(value=0.0),
                   biso=rx.Parameter(value=-0.1, min=-1.0, max=25.0))
    structure = rx.Structure(phases=[rx.Phase(
        name="Al", space_group="Fm-3m", cell=rx.Cell.cubic(4.0495), atoms=[atom])])
    out = tmp_path / "negb.inp"
    out.write_text(from_structure(structure), encoding="utf-8")
    back = to_structure(read_topas_inp(out)).phases[0].atoms[0].biso
    assert back.value == pytest.approx(-0.1)


def test_write_topas_inp_refuses_a_single_quote_in_a_label(tmp_path):
    """Unlike `phase_name`, a `site` line's label and species are not
    quoted, so an unquoted `'` would open a TOPAS line comment and silently
    drop x/y/z/occ/beq for that site rather than surviving as a character."""
    structure = _cubic_al()
    structure.phases[0].atoms[0].label = "O'Brien"
    with pytest.raises(ValueError, match="""holds "'\""""):
        from_structure(structure)
    structure = _cubic_al()
    structure.phases[0].atoms[0].species = "Al'"
    with pytest.raises(ValueError, match="single quote"):
        from_structure(structure)


def test_write_topas_inp_is_reachable_at_the_top_level():
    assert rx.write_topas_inp is write_topas_inp


def test_write_topas_inp_refuses_a_non_finite_value():
    """`Parameter` does not forbid `inf` and a converged fit cannot reach one,
    but `repr` spells it `inf` and TOPAS does not parse that — so the file
    would be written and fail in someone else's program. Surfaced by the review
    pass on this writer's own branch and left as a design question; the answer
    is the same for all three foreign-format writers (WP-1118)."""
    structure = _cubic_al()
    structure.phases[0].cell.a.max = float("inf")
    structure.phases[0].cell.a.value = float("inf")
    with pytest.raises(ValueError, match="does not parse"):
        from_structure(structure)


def test_an_anisotropic_sites_beq_is_refused_non_finite_too():
    """The one number this writer spells without a tail.

    An anisotropic site's ``beq`` is forced held whatever its ``vary`` says, so
    it goes out as a bare ``repr`` rather than through :func:`_tail` — which is
    why the refusal lives one rank down, in ``_number``.  Carried by ``_tail``
    alone, this is exactly the value that would have escaped it: ``biso``'s own
    ``< 0`` guard passes ``inf``, and ``beq ! inf`` is a file TOPAS cannot
    read.
    """
    cell = rx.Cell.cubic(5.62)
    atom = rx.Atom(
        label="Na1", species="Na1+",
        x=rx.Parameter(value=0.0), y=rx.Parameter(value=0.0),
        z=rx.Parameter(value=0.0), occ=rx.Parameter(value=1.0),
        biso=rx.Parameter(value=1.026, min=0.0, max=25.0, unit="A^2"),
        aniso=rx.AnisoU(
            u11=rx.Parameter(value=0.013, unit="A^2"),
            u22=rx.Parameter(value=0.013, unit="A^2"),
            u33=rx.Parameter(value=0.013, unit="A^2"),
            u12=rx.Parameter(value=0.0, unit="A^2"),
            u13=rx.Parameter(value=0.0, unit="A^2"),
            u23=rx.Parameter(value=0.0, unit="A^2")))
    structure = rx.Structure(phases=[rx.Phase(
        name="NaCl", space_group="Fm-3m", cell=cell, atoms=[atom])])
    atom.biso.max = float("inf")
    atom.biso.value = float("inf")
    with pytest.raises(ValueError, match="does not parse"):
        from_structure(structure)


def test_write_topas_inp_refuses_a_line_break_in_a_phase_name():
    """An `.inp` is read line by line, so a break makes the name come back cut
    at it — a silent rename rather than a failure — and hands the remainder to
    the reader as a keyword line of its own. `write_record` refuses the same
    accident one format over."""
    structure = _cubic_al()
    structure.phases[0].name = "apa\ntite"
    with pytest.raises(ValueError, match="line break"):
        from_structure(structure)


# --------------------------------------------------------------------------
# the magnetic writer (WP-1328): `mag_space_group`, `mlx mly mlz`, `mg`
# --------------------------------------------------------------------------

#: One cell per class the moment basis can tell apart: an orthorhombic cell
#: (edges unequal, so the per-axis scale already turns a two-axis moment), a
#: monoclinic one (β obtuse, the cell TOPAS was measured on — the moment-basis
#: note on ``TopasSite.moment`` in ``io/projects/topas.py``) and an
#: oblique triclinic one (no angle 90°). Each with a type-I group whose general
#: position leaves the moment unconstrained, so any three components are legal.
_MAGNETIC_CASES = {
    "orthorhombic": ("62.441", "P n m a", (5.2, 6.9, 8.4, 90.0, 90.0, 90.0)),
    "monoclinic": ("14.75", "P 1 21/c 1", (5.2, 6.9, 8.4, 90.0, 115.0, 90.0)),
    "oblique": ("2.4", "P -1", (5.2, 6.9, 8.4, 81.3, 115.0, 97.7)),
}


def _magnetic_phase(case, moment=(2.08, -2.07, 2.52), *, vary=True, g=None,
                    species="Fe3+", ion=None):
    bns, sg, (a, b, c, al, be, ga) = _MAGNETIC_CASES[case]
    cell = rx.Cell(a=rx.Parameter(value=a), b=rx.Parameter(value=b),
                   c=rx.Parameter(value=c), alpha=rx.Parameter(value=al),
                   beta=rx.Parameter(value=be), gamma=rx.Parameter(value=ga))
    fe = rx.Atom(label="Fe1", species=species,
                 x=rx.Parameter(value=0.13, vary=True),
                 y=rx.Parameter(value=0.27), z=rx.Parameter(value=0.41),
                 biso=rx.Parameter(value=0.4, min=0.0, max=25.0, unit="A^2"),
                 moment=rx.Moment.from_values(moment, ion or species, g=g,
                                              vary=vary))
    o = rx.Atom(label="O1", species="O2-", x=rx.Parameter(value=0.31),
                y=rx.Parameter(value=0.07), z=rx.Parameter(value=0.19))
    return rx.Phase(name=f"Fe_{case}", space_group=sg, cell=cell,
                    atoms=[fe, o], magnetic_symmetry=bns)


def _round_trip(structure, tmp_path, diagnostics=None):
    out = tmp_path / "magnetic.inp"
    rx.write_topas_inp(structure, out)
    return to_structure(read_topas_inp(out), diagnostics=diagnostics), out


@pytest.mark.parametrize("case", sorted(_MAGNETIC_CASES))
def test_write_topas_inp_round_trips_a_magnetic_phase(case, tmp_path):
    """Written and read back, a magnetic phase is the same phase: the group
    (operators, centrings and every metadata field the number carries), the
    nuclear group, the moment within one ulp and its refine flag, and the Landé g.
    The file states it the way TOPAS's own magnetic examples do —
    `mag_space_group` and no `space_group` — with `mlx` in the fractional
    basis TOPAS was measured to use, i.e. the stored μ_B over the edge."""
    phase = _magnetic_phase(case, g=2.0)
    diags: list = []
    back, out = _round_trip(rx.Structure(phases=[phase]), tmp_path, diags)
    text = out.read_text(encoding="utf-8")
    assert f"mag_space_group {_MAGNETIC_CASES[case][0]}\n" in text
    assert "space_group \"" not in text
    assert "mag_only" not in text
    (built,) = back.phases
    assert built.magnetic_symmetry == phase.magnetic_symmetry
    assert (get_spacegroup(built.space_group).xhm()
            == get_spacegroup(phase.space_group).xhm())
    got, want = built.atoms[0].moment, phase.atoms[0].moment
    assert got.values() == pytest.approx(want.values(), rel=2.3e-16, abs=0)
    # WP-2341 B2: the reader carries the file's flag again
    assert got.vary is None
    assert got.ion == want.ion and got.g == 2.0
    assert built.atoms[1].moment is None
    for key in ("x", "y", "z", "occ", "biso"):
        _assert_parameter_equal(getattr(phase.atoms[0], key),
                                getattr(built.atoms[0], key))
    assert {d.code for d in diags} >= {"TOPAS_MAGNETIC_GROUP_READ",
                                       "TOPAS_MOMENT_CONVENTION"}


def test_write_topas_inp_writes_mlx_in_topas_fractional_basis(tmp_path):
    """The measured numbers (the moment-basis note on ``TopasSite.moment`` in
    ``io/projects/topas.py``): TOPAS's `mlx 0.4 mly -0.3 mlz 0.3` on the 5.2 /
    6.9 / 8.4 Å cell is (2.08, -2.07, 2.52) μ_B crystal-axis — measured against
    TOPAS 6's own intensities — so writing that moment gives those three
    components back, and a held moment writes `!` on all three."""
    phase = _magnetic_phase("monoclinic", vary=False)
    text = from_structure(rx.Structure(phases=[phase]))
    (site,) = [ln for ln in text.splitlines() if "site Fe1" in ln]
    values = {k: float(v) for k, v in
              re.findall(r"\b(ml[xyz]) ! (\S+)", site)}
    assert values == pytest.approx({"mlx": 0.4, "mly": -0.3, "mlz": 0.3},
                                   rel=1e-15)
    assert "mg" not in site.split()        # no g stated, none written


@pytest.mark.parametrize("ion, written", [("Fe4+", "Fe+4"), ("Mn1+", "Mn+1")])
def test_write_topas_inp_a_magnetic_site_keeps_an_ion_the_xray_table_lacks(
        ion, written, tmp_path):
    """TOPAS takes the magnetic form factor from the `occ` species, and rietx
    computes the moment from the ion, so the X-ray table's neutral fallback
    (WP-1527) must not reach a magnetic site, nor its diagnostic."""
    phase = _magnetic_phase("orthorhombic", species=ion)
    diags: list = []
    out = tmp_path / "m.inp"
    rx.write_topas_inp(rx.Structure(phases=[phase]), out, diagnostics=diags)
    text = out.read_text(encoding="utf-8")
    (site,) = [line for line in text.splitlines() if "site Fe1" in line]
    assert f"occ {written} " in site
    assert not [d for d in diags if d.code == "TOPAS_SPECIES_WRITTEN_NEUTRAL"]


def test_write_topas_inp_moment_round_trips_within_one_ulp(tmp_path):
    """The stated tolerance, measured through the file. The reader stores
    `mlx * a` and the writer writes `m / a`, and `(m / a) * a` misses `m` by
    one ulp for about one moment in eight; no neighbouring double of the
    quotient hits where it misses (checked while writing this), so one ulp is
    the bound and not a shortfall of the writer. 60 random moments on each
    cell class, every component within one ulp."""
    import math
    import random

    rng = random.Random(1328)
    for case in sorted(_MAGNETIC_CASES):
        phases = [_magnetic_phase(case, moment=[rng.uniform(-8, 8)
                                                for _ in range(3)])
                  .model_copy(update={"name": f"p{i}"}) for i in range(60)]
        back, _ = _round_trip(rx.Structure(phases=phases), tmp_path)
        exact = 0
        for orig, built in zip(phases, back.phases):
            for m, got in zip(orig.atoms[0].moment.values(),
                              built.atoms[0].moment.values()):
                assert abs(got - m) <= math.ulp(m)
                exact += got == m
        assert exact > 0.8 * 3 * len(phases), (case, exact)


def test_write_topas_inp_flips_521s_refusal_for_mnf2(tmp_path):
    """#521's refusal was the stopgap; TOPAS now writes MnF₂'s moment. The
    fixture's species is set to its ion, which is the one TOPAS field both
    come from (`occ Mn2+`)."""
    from tests.test_magnetic import _mnf2

    phase = _mnf2()
    mn = phase.atoms[0].model_copy(update={"species": "Mn2+"})
    phase = phase.model_copy(update={"atoms": [mn, phase.atoms[1]]})
    back, _ = _round_trip(rx.Structure(phases=[phase]), tmp_path)
    assert back.phases[0].magnetic_symmetry.bns_number == "136.499"
    assert back.phases[0].atoms[0].moment.values() == (0.0, 0.0, 4.6)


def _refused(phase, match):
    with pytest.raises(ValueError, match=match) as err:
        from_structure(rx.Structure(phases=[phase]))
    assert repr(phase.name) in str(err.value)
    assert "a TOPAS `.inp`" in str(err.value)


def test_write_topas_inp_refuses_a_magnetic_ion_other_than_the_species():
    """TOPAS keys both the X-ray f0 and the magnetic form factor on the site's
    `occ` species, so a species and an ion that differ cannot both be stated —
    `_mnf2()` as written (species "Mn", ion "Mn2+") is that case."""
    from tests.test_magnetic import _mnf2

    _refused(_mnf2(), r"species 'Mn' and magnetic ion 'Mn2\+'")


def test_write_topas_inp_refuses_a_group_in_a_non_standard_setting():
    """`mag_space_group N` generates N's standard-setting operators, so a
    group stated in another setting would propagate the moments over other
    operations: 14.75 with its origin moved by a quarter along a."""
    from rietx.schemas.structure import MagneticSymmetry

    phase = _magnetic_phase("monoclinic")
    ops, cent = (MagneticSymmetry.model_validate("14.75").group()
                 .transformed("a,b,c;1/4,0,0").xyz_strings())
    other = phase.model_copy(update={
        "magnetic_symmetry": MagneticSymmetry(operations=list(ops),
                                              centerings=list(cent))})
    _refused(other, r"BNS 14\.75 in a setting other than the standard one")


def test_write_topas_inp_refuses_a_nuclear_group_above_the_family_group():
    """A `str` with `mag_space_group` generates its atoms with the magnetic
    operators, so a phase refined under a larger parent (issue #457's tier 1)
    would lose part of each parent orbit: Pnma's positions under P2₁/c's
    magnetic group."""
    phase = _magnetic_phase("monoclinic").model_copy(update={
        "space_group": "P n m a",
        "cell": _magnetic_phase("orthorhombic").cell})
    _refused(phase, r"family group .* is 'P 1 21/c 1'")
    # the message names the orbits the groups' difference costs (#715)
    _refused(phase, r"only part of their orbit .*'Fe1' \(4 of 8\), 'O1' \(4 of 8\)")


def test_the_family_group_refusal_says_when_no_orbit_is_split():
    """The refusal tests the groups, and its message used to claim lost
    orbits whatever the sites. On Pnma's mirror (y = 1/4) each site has four
    positions under both groups, so nothing would vanish, and the message
    says what would differ instead: the site symmetry TOPAS refines under."""
    base = _magnetic_phase("monoclinic")
    phase = base.model_copy(update={
        "space_group": "P n m a",
        "cell": _magnetic_phase("orthorhombic").cell,
        "atoms": [a.model_copy(update={"y": a.y.model_copy(update={"value": 0.25})})
                  for a in base.atoms]})
    with pytest.raises(ValueError) as refused:
        from_structure(rx.Structure(phases=[phase]))
    message = str(refused.value)
    assert "Every listed site keeps its orbit" in message
    assert "only part of their orbit" not in message
    assert "'P 1 21/c 1'" in message


def test_the_family_group_refusal_names_gained_positions_under_a_smaller_group():
    """The refusal is a groups inequality, so the nuclear group can be the
    smaller one. Under P 1 each site is one position and P2₁/c's magnetic
    operators make four, so the message names positions gained, never an
    orbit lost."""
    phase = _magnetic_phase("monoclinic").model_copy(update={"space_group": "P 1"})
    with pytest.raises(ValueError) as refused:
        from_structure(rx.Structure(phases=[phase]))
    message = str(refused.value)
    assert "only part of their orbit" not in message
    assert re.search(r"positions the fitted model does not hold .*'Fe1' "
                     r"\(4 against 1\), 'O1' \(4 against 1\)", message)


def test_the_family_group_refusal_does_not_name_a_remedy_that_loops(tmp_path):
    """The refusal used to say "Restate the phase under 'P 1 21/c 1' (a magCIF
    read with nuclear_group='file' does this)".  Followed literally, it does
    not: the CIF round trip keeps the parent's sites under the parent's group
    and the writer refuses the result again with the same text (5 of 5 cases
    in an exporter benchmark).  The advice is gone, and this pins the loop
    the old advice walked into, so a reader that does restate the phase turns
    this test red and the message can name the route again."""
    phase = _magnetic_phase("monoclinic").model_copy(update={
        "space_group": "P n m a",
        "cell": _magnetic_phase("orthorhombic").cell})
    structure = rx.Structure(phases=[phase])
    with pytest.raises(ValueError) as first:
        write_topas_inp(structure, tmp_path / "a.inp")
    assert "does this" not in str(first.value)
    assert "Structure.to_cif" in str(first.value)

    structure.to_cif(tmp_path / "a.cif")
    restated = rx.Structure.from_cif(tmp_path / "a.cif", nuclear_group="file")
    assert restated.phases[0].space_group == "P n m a"      # not restated
    with pytest.raises(ValueError, match="family group"):
        write_topas_inp(restated, tmp_path / "b.inp")


def test_write_topas_inp_refuses_a_group_with_no_moment():
    phase = _magnetic_phase("oblique")
    bare = phase.model_copy(update={"atoms": [
        a.model_copy(update={"moment": None}) for a in phase.atoms]})
    _refused(bare, "a magnetic group and no site moment")


def test_write_topas_inp_refuses_a_parent_propagation_vector():
    phase = _magnetic_phase("oblique")
    mag = phase.magnetic_symmetry.model_copy(
        update={"parent": MagneticParent(propagation_vectors=(("0", "0", "1/2"),))})
    _refused(phase.model_copy(update={"magnetic_symmetry": mag}),
             r"parent propagation vector k = \(0, 0, 1/2\)")


def test_the_parent_k_refusal_names_an_export_that_keeps_it(tmp_path):
    """Issue #611: the refusal advised a magCIF, and the magCIF writer drops
    the parent k too (a supercell is written as k = 0 in its own cell).  The
    advice now says so and names the `Structure`'s own JSON, and both halves
    of that sentence are checked against what the two writers do."""
    phase = _magnetic_phase("oblique")
    mag = phase.magnetic_symmetry.model_copy(
        update={"parent": MagneticParent(propagation_vectors=(("0", "0", "1/2"),))})
    st = rx.Structure(phases=[phase.model_copy(update={"magnetic_symmetry": mag})])
    with pytest.raises(ValueError) as err:
        from_structure(st)
    msg = str(err.value)
    assert "drops the parent k too" in msg
    assert "Structure.model_dump_json" in msg
    assert not re.search(r"magCIF \(Structure\.to_cif\) is the export", msg)
    # the magCIF route: k does not survive
    path = tmp_path / "k.mcif"
    st.to_cif(str(path))
    back = rx.Structure.from_cif(path).phases[0].magnetic_symmetry
    assert back.parent is None
    # the JSON route: it does
    js = rx.Structure.model_validate_json(st.model_dump_json())
    assert js.phases[0].magnetic_symmetry.parent.propagation_vectors == (
        ("0", "0", "1/2"),)


def test_write_topas_inp_refuses_a_k_hypothesis_on_a_nuclear_phase():
    """`Phase.propagation_vector` used to be dropped from a `.inp` in silence."""
    phase = _cubic_al().phases[0].model_copy(
        update={"propagation_vector": ("1/2", "0", "0")})
    _refused(phase, r"propagation vector k = \(1/2, 0, 0\)")


def test_write_topas_inp_carries_the_group_symbol_as_a_comment(tmp_path):
    phase = _magnetic_phase("orthorhombic")
    mag = phase.magnetic_symmetry.model_copy(update={"symbol": "Pnma"})
    phase = phase.model_copy(update={"magnetic_symmetry": mag})
    back, out = _round_trip(rx.Structure(phases=[phase]), tmp_path)
    assert "' magnetic group symbol (not read): Pnma" in out.read_text(encoding="utf-8")
    assert back.phases[0].magnetic_symmetry.symbol is None


# ---- WP-1530: the last silences of the reader

_ONE_PHASE = ('str\nphase_name "A"\nspace_group "P1"\na 4.0\n'
              'site A1 x 0 y 0 z 0 occ Na+1 1 beq b 0.5\n')


@pytest.mark.parametrize("line, terms, refined", [
    ("bkg @ 40 -3 2", 3, True),
    ("bkg ! 40 -3 2", 3, False),
    ("bkg 40 -3 2", 3, False),
    ("bkg ! 40`_0.2 -3`_0.1 2`_0.1", 3, False),
    ("bkg ! 40 @ -3 2", 3, True),
])
def test_a_held_background_list_reports_its_length_and_that_it_was_held(
        tmp_path, line, terms, refined):
    """#652: `bkg ! c0 c1 …` read `background_terms = None`. The marker sticks
    until the other one appears, and the first row is the refined positive arm."""
    model = read_topas_inp(_inp(tmp_path, "bkgheld.inp",
                                f'xdd "a.xye"\n{line}\n' + _ONE_PHASE))
    assert (model.background_terms, model.background_refined) == (terms, refined)


def test_a_file_with_no_bkg_states_neither(tmp_path):
    model = read_topas_inp(_inp(tmp_path, "nobkg.inp", 'xdd "a.xye"\n' + _ONE_PHASE))
    assert (model.background_terms, model.background_refined) == (None, None)


@pytest.mark.parametrize("macro", ["RAW", "XDD", "XYE", "XY", "DAT", "BRML", "SST"])
def test_two_macro_opened_datasets_are_two_datasets(tmp_path, macro):
    """#616: `RAW(a)` and `RAW(b)` read `n_datasets 0`, and both phases were
    built into one `Structure`. The `xdd "a"` control already refused."""
    model = read_topas_inp(_inp(
        tmp_path, "twomacro.inp",
        f'{macro}(a)\n' + _ONE_PHASE +
        f'{macro}(b)\n' + _ONE_PHASE.replace('"A"', '"B"')))
    assert model.n_datasets == 2
    assert [ph.dataset for ph in model.phases] == [0, 1]
    with pytest.raises(TopasInpError, match="2 datasets"):
        to_structure(model)
    assert len(to_structure(model, dataset=1).phases) == 1


def test_one_macro_opened_dataset_is_dataset_zero_and_a_bare_name_is_not_a_call(
        tmp_path):
    """The positive arm: a single `RAW(a)` builds as before, its phase now
    dataset 0 rather than `None`. A bare `XY` is no macro call."""
    model = read_topas_inp(_inp(tmp_path, "onemacro.inp",
                                'RAW(a)\n' + _ONE_PHASE))
    assert model.n_datasets == 1 and model.phases[0].dataset == 0
    assert len(to_structure(model).phases) == 1
    bare = read_topas_inp(_inp(tmp_path, "bare.inp", 'xdd "a.xye"\nXY 1\n' + _ONE_PHASE))
    assert bare.n_datasets == 1


@pytest.mark.parametrize("line, name", [
    ("Peak_Shape_Macro(0.1)", "Peak_Shape_Macro"),
    ("My_Include_Macro(1, 2)", "My_Include_Macro"),
])
def test_a_call_to_a_name_nothing_defines_is_reported(tmp_path, line, name):
    """#651: an undefined macro call was dropped with `partial=False` and no
    diagnostic, indistinguishable from the control."""
    diagnostics: list = []
    model = read_topas_inp(_inp(tmp_path, "undef.inp",
                                f'xdd "a.xye"\n{line}\n' + _ONE_PHASE),
                           diagnostics=diagnostics)
    assert model.coverage.unread_calls == (name,)
    assert model.coverage.partial
    hits = [d for d in diagnostics if d.code == "TOPAS_FEATURES_NOT_IMPORTED"]
    assert len(hits) == 1 and f"{name}(…)" in hits[0].message


def test_a_defined_macro_a_read_macro_and_an_equation_are_not_unread_calls(tmp_path):
    """The positive arm: the file's own macro, a registry macro, a cell macro,
    an emission macro, a data macro and an equation function all pass."""
    inp = _inp(tmp_path, "defined.inp",
               'macro My_Shape(w) { lor_fwhm w }\n'
               'RAW(a)\n  CuKa2(0.0001)\n  My_Shape(0.1)\n  Zero_Error(0)\n'
               'str\nphase_name "A"\nspace_group "P m -3 m"\nCubic(4.0)\n'
               'prm t = Sin(1) + Max(1, 2);\n'
               'site A1 x 0 y 0 z 0 occ Na+1 1 beq b 0.5\n')
    assert read_topas_inp(inp).coverage.unread_calls == ()


@pytest.mark.parametrize("name", sorted(coverage.STANDARD_MACROS
                                        | coverage.EQUATION_FUNCTIONS))
def test_no_reference_macro_or_function_is_an_unread_call(name):
    """WP-1530: `LP_Factor(26.4)` and the reference's other library macros read
    as "called and not read", so the report named things that are no typo.
    Every macro §22.1 lists with arguments, and every Table 3-1 function, is
    accounted for: a registry row, a read, or the model-free list."""
    from rietx.io.projects import topas as T

    text = f"{name}(1)\n"
    assert T._unread_calls(text, text) == ()


def test_the_allowlist_is_the_reference_s_and_every_reference_macro_has_a_place():
    """The partition behind the test above, both ways. A model-free name comes
    from the index and from nowhere else; a standard macro the reader neither
    reads nor allowlists has a registry row, so it is *named* when called."""
    from rietx.io.projects import topas as T

    assert coverage.MODEL_FREE_MACROS <= coverage.STANDARD_MACROS
    assert not coverage.MODEL_FREE_MACROS & coverage.MACROS
    read = (set(T._CELL_MACROS) | set(T._READ_MACROS)
            | set(T._DATA_FILE_MACROS))
    rest = coverage.STANDARD_MACROS - read - coverage.MODEL_FREE_MACROS
    unrowed = {m for m in rest - coverage.MACROS
               if not T._EMISSION_MACRO.fullmatch(m)}
    assert unrowed == set()
    # §22.1.1's xdd macros, plus the two the #616 report's index added.
    assert set(T._DATASET_MACROS) == {
        "RAW", "DAT", "XDD", "XY", "XYE", "SCR", "SHELX_HKL4", "BRML", "SST"}


@pytest.mark.parametrize("line", [
    "Rp_Peak(0.1)",        # in no index of the version 9 reference
    "Atan(0.5)",           # Table 3-1 spells it ArcTan
    "lor_fwhmm(0.1)",
])
def test_a_name_outside_the_reference_is_still_an_unread_call(tmp_path, line):
    """The negative arm: the allowlist did not become a catch-all."""
    model = read_topas_inp(_inp(tmp_path, "outside.inp",
                                f'xdd "a.xye"\n{line}\n' + _ONE_PHASE))
    assert model.coverage.unread_calls == (line.split("(")[0],)


def test_a_macro_opened_dataset_names_its_file(tmp_path):
    """WP-1530: `RAW(a)` counted as a dataset but `data_files` read `[]`. Each
    opener contributes the file it names, in file order: a macro's first
    argument as written (§22.1.1's `path_no_ext` stays without one), a bare
    `xdd` path as one token rather than the rest of its line."""
    text = ('RAW(..\\pbso4)\n' + _ONE_PHASE
            + 'XY("b c", 0.01)\n' + _ONE_PHASE.replace('"A"', '"B"')
            + 'xdd d.xy x_calculation_step 0.01\n'
            + _ONE_PHASE.replace('"A"', '"C"')
            + 'xdd "e f.xye"\n' + _ONE_PHASE.replace('"A"', '"D"')
            + 'SHELX_HKL4(g)\n' + _ONE_PHASE.replace('"A"', '"E"'))
    model = read_topas_inp(_inp(tmp_path, "files.inp", text))
    assert model.n_datasets == 5
    assert model.data_files == ["..\\pbso4", "b c", "d.xy", "e f.xye", "g"]
    assert [ph.dataset for ph in model.phases] == [0, 1, 2, 3, 4]


def test_a_bare_macro_path_may_hold_parentheses(tmp_path):
    model = read_topas_inp(_inp(tmp_path, "paren.inp",
                                'RAW(C:\\d (old)\\a, 1)\n' + _ONE_PHASE))
    assert model.data_files == ["C:\\d (old)\\a"]


def test_an_xdd_naming_no_file_records_none(tmp_path):
    """A bare path is the opener's own line: the next line's `bkg` is no file."""
    model = read_topas_inp(_inp(tmp_path, "nofile.inp",
                                'xdd\n  bkg @ 1 2\n' + _ONE_PHASE))
    assert model.n_datasets == 1 and model.data_files == []


def test_a_time_of_flight_macro_names_its_file(tmp_path):
    model = read_topas_inp(_inp(tmp_path, "tof.inp",
                                'TOF_XYE(bank1.xye, 0.5)\n' + _ONE_PHASE))
    assert model.data_files == ["bank1.xye"]


@pytest.mark.parametrize("macro", ["SCR", "SHELX_HKL4", "BRML"])
def test_every_data_macro_refuses_an_unexpandable_loop(tmp_path, macro):
    """One list feeds the openers and the loop refusal, so a data macro added
    to one reaches the other (`SCR` and `SHELX_HKL4` are new to both)."""
    with pytest.raises(TopasInpError, match=f"through `{macro}`"):
        read_topas_inp(_inp(tmp_path, "loop.inp",
                            f'{macro}(a)\n' + _ONE_PHASE
                            + 'for strs { lor_fwhm 0.1 }\n'))


# --------------------------- a moment component its site symmetry forbids


def _mnf2_ion(vary: bool):
    """Rutile MnF2 (BNS 136.499): Mn on 2a with the moment along c only."""
    from tests.test_magnetic import _mnf2

    phase = _mnf2(vary=vary)
    return phase.model_copy(update={"atoms": [
        a.model_copy(update={"species": "Mn2+"}) if a.species == "Mn" else a
        for a in phase.atoms]})


def _moment_line(path: Path) -> str:
    [line] = [ln for ln in path.read_text(encoding="utf-8").splitlines()
              if "site Mn" in ln]
    return line


def test_a_forbidden_moment_component_is_written_held(tmp_path):
    """TOPAS stops on ``mlx @ 0.0`` for a component the site symmetry forces to
    zero ("Magnetic moment mlx of site Mn cannot be refined as it has no
    derivative", abnormal termination).  Only the allowed component, mlz on
    MnF2's 2a, carries the refine flag."""
    path = tmp_path / "mnf2.inp"
    write_topas_inp(rx.Structure(phases=[_mnf2_ion(vary=True)]), path)
    line = _moment_line(path)
    assert "mlx ! 0.0 mly ! 0.0 mlz @ " in line, line
    back = to_structure(read_topas_inp(path)).phases[0]
    # WP-2341 B2: the reader carries the file's flag again
    assert back.atoms[0].moment.vary is None


def test_a_held_moment_stays_held_on_every_component(tmp_path):
    path = tmp_path / "held.inp"
    write_topas_inp(rx.Structure(phases=[_mnf2_ion(vary=False)]), path)
    line = _moment_line(path)
    assert "@" not in line.split("mlx")[1], line


def test_every_component_of_a_general_moment_keeps_its_flag(tmp_path):
    """The negative arm: where the symmetry allows all three (P 1, group 1.1)
    nothing is held back."""
    phase = rx.Phase(
        name="p1", space_group="P 1", cell=rx.Cell.cubic(4.0),
        atoms=[rx.Atom(label="Mn", species="Mn2+", x=rx.Parameter(value=0.1),
                       y=rx.Parameter(value=0.2), z=rx.Parameter(value=0.3),
                       biso=rx.Parameter(value=0.4),
                       moment=rx.Moment.from_values((1.0, 2.0, 3.0), "Mn2+",
                                                    vary=True))],
        magnetic_symmetry="1.1")
    path = tmp_path / "general.inp"
    write_topas_inp(rx.Structure(phases=[phase]), path)
    line = _moment_line(path)
    assert "mlx @ " in line and "mly @ " in line and "mlz @ " in line, line


# ---------------------------------------- what TOPAS accepts of a written group


_HEX_ZNO = rx.Cell(a=rx.Parameter(value=3.2495), b=rx.Parameter(value=3.2495),
                   c=rx.Parameter(value=5.2069), alpha=rx.Parameter(value=90.0),
                   beta=rx.Parameter(value=90.0), gamma=rx.Parameter(value=120.0))


def _atom(label, species, x, y, z, **kw):
    return rx.Atom(label=label, species=species,
                   x=rx.Parameter(value=x), y=rx.Parameter(value=y),
                   z=rx.Parameter(value=z),
                   biso=rx.Parameter(value=0.5, min=0.0, max=25.0), **kw)


def _space_group_line(path: Path) -> str:
    [line] = [ln for ln in path.read_text(encoding="utf-8").splitlines()
              if ln.strip().startswith("space_group")]
    return line.split('"')[1]


@pytest.mark.parametrize("symbol, written", [
    ("F d -3 m:1", "Fd-3mS"),     # TOPAS names no ":1": its first setting is the S suffix
    ("P n -3 m:1", "Pn-3mS"),
    ("P 4/n c c:1", "P4/nccS"),   # the bare symbol is the one TOPAS stops on here
    ("P b a n:1", "P b a n"),     # S is not found for #50 and #68's axis permutations
    ("F d -3 m:2", "F d -3 m:2"),  # the second setting is the one TOPAS suffixes
    ("R -3 c:H", "R -3 c:H"),
    ("R -3 c:R", "R -3 c:R"),
    ("P 63 m c", "P 63 m c"),
])
def test_origin_choice_one_is_written_in_a_spelling_topas_accepts(
        tmp_path, symbol, written):
    """TOPAS 6 stops on ``space_group "F d -3 m:1"`` ("Space group not found in
    sgcom5.cpp") and its Technical Reference suffixes only the second setting
    (``I_41/A_M_D:2``).  Each spelling here was run through TOPAS 6 and
    generates the operators of the group it names (the writer's own comment on
    ``_topas_space_group`` has the survey), and each reads back as that group."""
    structure = rx.Structure(phases=[rx.Phase(
        name="p", space_group=symbol, cell=rx.Cell.cubic(5.43),
        atoms=[_atom("A", "Si", 0.0, 0.0, 0.0)])])
    path = tmp_path / "p.inp"
    write_topas_inp(structure, path)
    assert _space_group_line(path) == written
    back = get_spacegroup(normalize_space_group(written))
    assert back.xhm() == get_spacegroup(symbol).xhm()


def test_a_written_first_setting_reads_back_without_an_assumption(tmp_path):
    """The writer's ``Fd-3mS`` is TOPAS's own statement of the setting, so
    reading it is a translation (``TOPAS_ORIGIN_TRANSLATED``), never the
    ``SPACE_GROUP_SETTING_ASSUMED`` a bare symbol earns."""
    structure = rx.Structure(phases=[rx.Phase(
        name="p", space_group="F d -3 m:1", cell=rx.Cell.cubic(5.43),
        atoms=[_atom("A", "Si", 0.0, 0.0, 0.0)])])
    path = tmp_path / "p.inp"
    write_topas_inp(structure, path)
    assert _space_group_line(path) == "Fd-3mS"
    diagnostics: list = []
    model = read_topas_inp(path, diagnostics=diagnostics)
    assert get_spacegroup(model.phases[0].space_group).xhm() == "F d -3 m:1"
    assert not [d for d in diagnostics if d.code == "SPACE_GROUP_SETTING_ASSUMED"]


def test_a_site_near_a_special_position_is_written_on_it(tmp_path):
    """The ICSD's ``x 0.3333 y 0.6667`` for ZnO's 2b site.  rietx expands it at
    1/3, 2/3 (2 positions); TOPAS read the rounded number as general and made
    12 ("equivalent positions at a distance of 0.000325 Angstroms").  The
    oracle is independent of rietx's tolerance: the written coordinates must
    generate exactly 2 distinct positions at 1e-9."""
    sg = get_spacegroup("P 63 m c")
    structure = rx.Structure(phases=[rx.Phase(
        name="zno", space_group="P 63 m c", cell=_HEX_ZNO,
        atoms=[_atom("Zn1", "Zn", 0.3333, 0.6667, 0.0),
               _atom("O1", "O", 0.3333, 0.6667, 0.382)])])
    path = tmp_path / "zno.inp"
    write_topas_inp(structure, path)
    sites = [ln for ln in path.read_text(encoding="utf-8").splitlines() if "site " in ln]
    for ln in sites:
        tokens = ln.split()
        x, y, z = (float(tokens[tokens.index(k) + 2]) for k in "xyz")
        positions = {tuple(np.round((np.array(op.apply_to_xyz([x, y, z])) % 1.0
                                     + 1e-12) % 1.0, 9))
                     for op in sg.operations()}
        assert len(positions) == 2, ln
    # stored coordinates are the caller's and are not rewritten
    assert structure.phases[0].atoms[0].x.value == 0.3333


def test_a_general_position_is_written_as_stored(tmp_path):
    """The negative arm: nothing near a special position, nothing moved."""
    structure = rx.Structure(phases=[rx.Phase(
        name="g", space_group="P 63 m c", cell=_HEX_ZNO,
        atoms=[_atom("A", "Zn", 0.3, 0.21, 0.1)])])
    path = tmp_path / "g.inp"
    write_topas_inp(structure, path)
    [site] = [ln for ln in path.read_text(encoding="utf-8").splitlines() if "site " in ln]
    assert "x ! 0.3 y ! 0.21 z ! 0.1" in site


def _rutile_with(**update):
    """A synthetic tetragonal phase (rutile's cell and sites) with ``update``."""
    def site(label, xyz, biso):
        return rx.Atom(label=label, species=label, x=rx.Parameter(value=xyz[0]),
                       y=rx.Parameter(value=xyz[1]), z=rx.Parameter(value=xyz[2]),
                       biso=rx.Parameter(value=biso, min=0.0, max=25.0))
    phase = rx.Phase(name="rutile", space_group="P 42/m n m",
                     cell=rx.Cell(**{k: rx.Parameter(value=v) for k, v in zip(
                         ("a", "b", "c", "alpha", "beta", "gamma"),
                         (4.5937, 4.5937, 2.9587, 90.0, 90.0, 90.0))}),
                     atoms=[site("Ti", (0.0, 0.0, 0.0), 0.5),
                            site("O", (0.3053, 0.3053, 0.0), 0.7)])
    return rx.Structure(phases=[phase.model_copy(update=update)])


def _stephens_block(cell, vary=True):
    """c384dbd7's tetragonal block, four unequal symmetry-allowed patterns:
    ``case_stephens_tetragonal``'s to the digit (the whole-input branch's
    ``tests/topas_export_cases.py``, to dedupe on its rebase)."""
    from rietx.crystallography.stephens import S_NAMES
    from rietx.schemas.structure import StephensStrain

    iso = StephensStrain.isotropic(1500.0, cell)
    scaled = dict(s400=2.0, s040=2.0, s004=6.0, s220=0.4, s202=1.5, s022=1.5)
    return StephensStrain.from_values(
        [v * scaled.get(n, 1.0) for n, v in zip(S_NAMES, iso.values())], vary=vary)


_LAMBDA = ("5.729577951308232e-05*D_spacing^2*Sqrt(Max((10105.597492347684)*H^4 + "
           "(4042.238996939074)*H^2*K^2 + (36540.682150972265)*H^2*L^2 + "
           "(10105.597492347684)*K^4 + (36540.682150972265)*K^2*L^2 + "
           "(176169.22411161533)*L^4, 0))")


def _all_widths(block):
    def width(v):
        return rx.Parameter(value=v, min=0.0, transform="softplus")
    return dict(microstrain=block, lor_size=width(0.03), gauss_strain=width(0.02),
                gauss_size=width(0.01))


def test_the_written_width_lines_are_the_ones_topas_ran(tmp_path):
    """The `str` states the Stephens block and the size and strain widths as
    `lor_fwhm`/`gauss_fwhm` equations, character for character the lines
    TOPAS-64 v6 ran for `test_topas_convolves_the_written_width_lines`'s
    fixtures (and, for the strain alone, a third kit file), one line of each
    at most, and names none of them. The block is held: a free one is written
    over its parameters' names (WP-1911)."""
    block = _stephens_block(_rutile_with().phases[0].cell, vary=False)
    cases = [
        (_rutile_with(microstrain=block),
         [f"  lor_fwhm = {_LAMBDA}*Tan(Th);"]),
        (_rutile_with(**_all_widths(block)),
         [f"  lor_fwhm = 0.03/Cos(Th) + {_LAMBDA}*Tan(Th);",
          "  gauss_fwhm = Sqrt(0.02*Tan(Th)^2 + 0.01/Cos(Th)^2);"]),
        # 1500 ppm isotropic strain, as `lor_strain` alone
        (_rutile_with(lor_strain=rx.Parameter(value=0.08594366926962348, min=0.0)),
         ["  lor_fwhm = 0.08594366926962348*Tan(Th);"]),
        # a block replaces the lor_strain it locks (WP-1467): Λ alone
        (_rutile_with(microstrain=block,
                      lor_strain=rx.Parameter(value=0.3, min=0.0)),
         [f"  lor_fwhm = {_LAMBDA}*Tan(Th);"]),
    ]
    for structure, expected in cases:
        diags: list = []
        write_topas_inp(structure, tmp_path / "w.inp", diagnostics=diags)
        lines = (tmp_path / "w.inp").read_text(encoding="utf-8").splitlines()
        assert [ln for ln in lines if "_fwhm" in ln] == expected
        assert sum(ln.startswith("  lor_fwhm") for ln in lines) == 1
        assert sum(ln.startswith("  gauss_fwhm") for ln in lines) <= 1
        # after the cell, before the first site
        at = lines.index(expected[0])
        assert lines[at - 1].startswith("  ga ") and lines[at + len(expected)].startswith(
            "  site ")
        assert not [d for d in diags if d.code == "TOPAS_FIELD_NOT_WRITTEN"]


def test_topas_convolves_the_written_width_lines():
    """The oracle: TOPAS-64 v6's zero-cycle Y_calc for a whole input whose `str`
    carries the lines above, against rietx's `predict()` of the same model.

    The model is `case_stephens_tetragonal`'s (the whole-input branch's
    `tests/topas_export_cases.py`): rutile with the block at scale 2e-3,
    neutrons at 1.594 Å, TCH U, V, W, X, Y = 0.05, -0.03, 0.04, 0.02, 0.01 and
    a three-term Chebyshev background. TOPAS convolves a `str`-level width into
    its peak type where rietx folds it into the TCH widths; that difference is
    the 2e-3, the wrong-model arms an order of magnitude and more beyond it.
    """
    import numpy as np

    from rietx.schemas.instrument import BackgroundChebyshev
    from rietx.schemas.structure import StephensStrain

    inst = rx.Instrument.constant_wavelength_neutron(1.594)
    prof = inst.profile.model_copy(update={
        k: getattr(inst.profile, k).model_copy(update={"value": v})
        for k, v in zip("uvwxy", (0.05, -0.03, 0.04, 0.02, 0.01))})
    inst = inst.model_copy(update={
        "profile": prof, "background": BackgroundChebyshev(coefficients=[
            rx.Parameter(value=v) for v in (300.0, -40.0, 15.0)])})
    scale = rx.Parameter(value=2.0e-3, min=0.0, transform="softplus")
    cell = _rutile_with().phases[0].cell
    block = _stephens_block(cell)

    def predict(x, **update):
        structure = _rutile_with(scale=scale, **update)
        return np.asarray(rx.Refinement(structure, inst, history=False).predict(x))

    def miss(fixture, y):
        return float(np.abs(fixture - y).max() / y.max())

    data = Path(__file__).parent / "data"
    lor = np.loadtxt(data / "topas_export_stephens_str_lor_fwhm_ycalc.txt")
    widths = np.loadtxt(data / "topas_export_widths_str_ycalc.txt")
    x = lor[:, 0]
    assert len(x) == 2800 and np.array_equal(widths[:, 0], x)

    iso = StephensStrain.isotropic(1500.0, cell, vary=False)
    y_block = predict(x, microstrain=block)
    assert miss(lor[:, 1], y_block) < 5e-3           # measured 2.04e-3
    assert miss(lor[:, 1], predict(x, microstrain=iso)) > 10 * 2.04e-3   # 3.47e-2
    assert miss(lor[:, 1], predict(x)) > 30 * 2.04e-3                    # 8.89e-2
    assert miss(widths[:, 1], predict(x, **_all_widths(block))) < 5e-3   # 1.80e-3
    assert miss(widths[:, 1], y_block) > 30 * 1.80e-3                    # 7.25e-2


def test_the_reader_reports_the_width_lines_it_does_not_read(tmp_path):
    """The round trip: the reader builds no width or block from the lines, and
    reports them under "peak profile" rather than dropping them in silence."""
    block = _stephens_block(_rutile_with().phases[0].cell)
    for update, keywords in (({"microstrain": block}, ("lor_fwhm",)),
                             (_all_widths(block), ("gauss_fwhm", "lor_fwhm"))):
        write_topas_inp(_rutile_with(**update), tmp_path / "r.inp")
        model = read_topas_inp(tmp_path / "r.inp")
        (phase,) = to_structure(model).phases
        assert phase.microstrain is None
        assert all(getattr(phase, k).value == 0.0 for k in (
            "lor_size", "lor_strain", "gauss_size", "gauss_strain"))
        (hit,) = model.coverage.reported
        assert hit.feature.name == "peak profile"
        assert hit.keywords == keywords and hit.phases == ("rutile",)


def test_what_the_file_states_whole_is_not_named(tmp_path):
    """The negative arm: a phase at every identity names nothing and writes the
    plain file, nor does an all-zero Stephens block or r = 1. An isotropic
    strain is written as its one line, and only extinction is named."""
    from rietx.schemas.structure import PreferredOrientation, StephensStrain

    write_topas_inp(_rutile_with(), tmp_path / "plain.inp")
    plain = (tmp_path / "plain.inp").read_text(encoding="utf-8")
    for quiet in (_rutile_with(),
                  _rutile_with(microstrain=StephensStrain.from_values([0.0] * 15)),
                  _rutile_with(preferred_orientation=PreferredOrientation(axis=(0, 0, 1)))):
        diags: list = []
        write_topas_inp(quiet, tmp_path / "q.inp", diagnostics=diags)
        assert diags == []
        assert (tmp_path / "q.inp").read_text(encoding="utf-8") == plain
    strained = _rutile_with(lor_strain=rx.Parameter(value=0.05, min=0.0),
                            extinction=rx.Parameter(value=40.0, min=0.0))
    diags = []
    write_topas_inp(strained, tmp_path / "iso.inp", diagnostics=diags)
    written = (tmp_path / "iso.inp").read_text(encoding="utf-8").splitlines()
    assert [ln for ln in written if ln not in plain.splitlines()] == [
        "  lor_fwhm = 0.05*Tan(Th);"]
    assert len(written) == len(plain.splitlines()) + 1
    [named] = diags
    assert named.code == "TOPAS_FIELD_NOT_WRITTEN"
    assert named.where == ["phases.0.extinction"]


def test_every_named_term_is_a_parameter_table_path(tmp_path):
    """``where`` is matched against ``ref.parameters()``, so each path must be
    a real entry: texture is ``….texture.c4_1``, not the block."""
    from rietx.params.vector import ParameterTable
    from rietx.schemas.instrument import Instrument
    structure = _rutile_with(
        texture=rx.SphericalHarmonicTexture(
            order=4, coefficients={"c4_0": rx.Parameter(value=0.3)}),
        extinction=rx.Parameter(value=40.0, min=0.0))
    diags: list = []
    write_topas_inp(structure, tmp_path / "t.inp", diagnostics=diags)
    [named] = diags
    assert sorted(named.where) == ["phases.0.extinction",
                                   "phases.0.texture.c4_0"]
    table = ParameterTable(structure, Instrument.debye_scherrer(wavelength=1.5406))
    assert set(named.where) <= {e.path for e in table.entries}


# ---- a parameter defined by an equation, with no `: value` tail (Tech Ref 2.5-2.6)
#
# TOPAS writes an equation's value back only where the input asks for it with
# `: 0` (Technical Reference v6, §2.5 p. 12), so `prm uA = 0.006*k;` is how such
# a declaration usually reads. Every slot naming one refused: the symbol table
# bound a `prm` only when it stated a number or one after `;:`. Every number
# below is invented, and chosen off every default (beq 0.5, occ 1, u 0, x 0), so
# a value that fell back to a seed cannot pass.

_EQ_PHASE = '''str
  phase_name "ABO3"
  space_group "P m -3 m"
  {cell}
  site A x 0 y 0 z 0 occ Sr+2 1 {a}
  site B x 0.5 y 0.5 z 0.5 occ Ti+4 1 {b}
  site O x {ox} y 0.5 z 0.5 occ O-2 {occ} beq 0.6
'''


def _eq_model(tmp_path, prms, *, cell="a 3.9", a="beq 0.45", b="beq 0.4",
              ox="0", occ="1"):
    text = prms + "\n" + _EQ_PHASE.format(cell=cell, a=a, b=b, ox=ox, occ=occ)
    return read_topas_inp(_inp(tmp_path, "eq.inp", text))


_U = "u11 {0} u22 {0} u33 {0}"

#: ``(the declarations, the site/cell slot, where the value lands, the value)``
#: — the brief's table, one row per spelling.
EQUATION_ROWS = [
    ("", dict(a=_U.format("0.0102")), "A.u11", 0.0102),
    ("", dict(a=_U.format("uA 0.0102")), "A.u11", 0.0102),
    ("", dict(a="beq !bA 0.45 min 0 max 3"), "A.beq", 0.45),
    ("prm uA 0.0102", dict(a=_U.format("=uA;")), "A.u11", 0.0102),
    ("prm k 1.7", dict(a=_U.format("=0.006*k;")), "A.u11", 0.006 * 1.7),
    ("prm d 0.17", dict(occ="=(3-d)/3;"), "O.occ", (3 - 0.17) / 3),
    ("prm k 1.7\nprm uA = 0.006*k; : 0.0102", dict(a=_U.format("=uA;")),
     "A.u11", 0.0102),
    # -- the four that refused: an equation `prm` with no tail
    ("prm k 1.7\nprm uA = 0.006*k;", dict(a=_U.format("=uA;")), "A.u11",
     0.006 * 1.7),
    ("prm k 1.7\nprm bB = 0.25*k;", dict(b="beq =bB;"), "B.beq", 0.25 * 1.7),
    ("prm k 1.7\nprm d = 0.1*k;", dict(occ="=(3-d)/3;"), "O.occ",
     (3 - 0.17) / 3),
    ("prm k 1.7\nprm xx = 0.01*k;", dict(ox="=xx;"), "O.x", 0.017),
]


def _landed(model, where):
    label, key = where.split(".")
    site = next(s for s in model.phases[0].sites if s.label == label)
    return {"u11": (site.adps or {}).get("u11"), "beq": site.beq,
            "occ": site.occupancy, "x": site.x}[key]


@pytest.mark.parametrize("prms, slots, where, value", EQUATION_ROWS)
def test_a_slot_naming_an_equation_prm_reads_its_value(tmp_path, prms, slots,
                                                        where, value):
    model = _eq_model(tmp_path, prms, **slots)
    assert _landed(model, where) == pytest.approx(value, rel=1e-12)


def test_a_chain_two_deep_reads_to_the_arithmetic_value(tmp_path):
    prms = ("prm T 300\nprm k 1.1\n"
            "prm f = 4.8e-5*(T+273.15) - 1.5e-2;\nprm u = f*k;")
    model = _eq_model(tmp_path, prms, a=_U.format("=u;"))
    expected = (4.8e-5 * (300 + 273.15) - 1.5e-2) * 1.1
    assert model.phases[0].sites[0].adps == pytest.approx(
        {"u11": expected, "u22": expected, "u33": expected}, rel=1e-12)
    # `u` reaches every parameter its chain does, which is what a refine flag
    # is inherited through.
    assert model.symbols["u"].refs == ("T", "f", "k")
    assert model.symbols["u"].vary is None       # a dependent parameter (§2.6)


def test_equations_are_not_evaluated_in_file_order(tmp_path):
    """§2.6: ``prm a2 = 2 a1;`` above ``prm a1 = 3;`` is legal and gives 6."""
    model = _eq_model(tmp_path, "prm a2 = 2*a1;\nprm a1 = 0.35;",
                      b="beq =a2;")
    assert model.phases[0].sites[1].beq == pytest.approx(0.7)
    assert symbol_table(strip_comments("prm a2 = 2*a1;\nprm a1 = 0.35;"))[
        "a2"] == pytest.approx(0.7)


def test_the_equation_outranks_the_number_written_after_it(tmp_path):
    """The number after ``;:`` is output: TOPAS replaces it with the equation's
    value at the end of a run and never reads it (Technical Reference version 9,
    § 2.9). So a ``k`` edited since the last run is the ``k`` that counts."""
    model = _eq_model(tmp_path, "prm k 1.7\nprm uA = 0.006*k; : 0.0111",
                      a=_U.format("=uA;: 0.0111"))
    assert model.phases[0].sites[0].adps["u11"] == pytest.approx(0.0102, rel=1e-12)
    assert model.symbols["uA"].refs == ("k",)


@pytest.mark.parametrize("prms, slot, names", [
    ("prm pa = pb;\nprm pb = pa;", "=pa;", ["pa -> pb -> pa", "cycle"]),
    ("", "=nope;", ["nope", "does not declare"]),
    ("prm k 1.7\nprm bA = bQ*k;", "=bA;", ["bQ", "does not declare"]),
    ("prm k 1.7\nprm bA = If(k > 1, 1, k);", "=bA;",
     ["bA", "If(k > 1, 1, k)", "does not evaluate"]),
    ("prm k 1.7\nprm bA = 2 % k;", "=bA;", ["bA", "2 % k", "does not evaluate"]),
])
def test_an_equation_that_does_not_resolve_still_refuses_naming_why(
        tmp_path, prms, slot, names):
    with pytest.raises(TopasInpError, match="cannot read beq") as err:
        _eq_model(tmp_path, prms, a=f"beq {slot}")
    for name in names:
        assert name in str(err.value)


@pytest.mark.parametrize("held, expected", [("", True), ("!", None)])
def test_a_cell_edge_through_a_chain_inherits_its_refine_flag(tmp_path, held,
                                                             expected):
    """``a = edge;`` is a dependent cell edge, so it is refined where anything
    its chain reaches is: ``edge = 1.95*k`` with ``k`` free is a refined cell,
    and reading it as held is a protocol the file did not record."""
    model = _eq_model(tmp_path, f"prm {held}k 1.7\nprm edge = 1.95*k;",
                      cell="a =edge;")
    assert model.phases[0].cell["a"] == pytest.approx(3.315)
    assert model.phases[0].vary.get("a") is expected


@pytest.mark.parametrize("held, expected", [("", True), ("!", None)])
def test_a_cell_macro_argument_through_a_chain_reads_and_inherits(
        tmp_path, held, expected):
    model = _eq_model(tmp_path, f"prm {held}k 1.7\nprm edge = 1.95*k;",
                      cell="Cubic(=edge;)")
    assert model.phases[0].cell["a"] == pytest.approx(3.315)
    assert model.phases[0].cell["c"] == pytest.approx(3.315)
    assert model.phases[0].vary.get("a") is expected


def test_scale_moment_wavelength_and_weight_percent_read_through_a_chain(
        tmp_path):
    """The scope of the fix: every keyword read through the symbol table."""
    prms = ("prm k 1.7\nprm s_eq = 3e-5*k;\nprm m_eq = 1.5*k;\n"
            "prm lam = 0.77*k;\nprm wp = 25*k;\n"
            "lam ymin_on_ymax 0.001 la 1 lo =lam; lh 0.5")
    model = _eq_model(tmp_path, prms,
                      cell="a 3.9\n  scale =s_eq;\n  weight_percent =wp;",
                      a="beq 0.45 mlx 0 mly 0 mlz =m_eq;")
    phase = model.phases[0]
    assert phase.scale == pytest.approx(5.1e-5)
    assert phase.weight_percent == pytest.approx(42.5)
    assert phase.sites[0].moment["mlz"] == pytest.approx(2.55)
    assert model.wavelength == pytest.approx(1.309)


def test_a_stated_scale_that_does_not_resolve_refuses(tmp_path):
    """It arrived None and was seeded 1e-4 at build: a stated number replaced
    by a default, the one outcome every other slot already refuses."""
    with pytest.raises(TopasInpError, match="cannot read scale.*nope"):
        _eq_model(tmp_path, "", cell="a 3.9\n  scale =nope;")


# ---- what a number after `;:` means, and `existing_prm` (#2608, #2609)
#
# Technical Reference version 9: § 2.9 (`: 0` asks for the equation's value after
# the run), § 2.10 (equations are not evaluated in file order), § 2.11
# (`existing_prm` is), § 2.7 (a `local` belongs to its dataset or phase). Every
# number is invented and off every default, as above.

def _said(tmp_path, prms, **slots):
    """The model, and what the reader said it could not settle."""
    diags: list = []
    text = prms + "\n" + _EQ_PHASE.format(**{
        **dict(cell="a 3.9", a="beq 0.45", b="beq 0.4", ox="0", occ="1"), **slots})
    model = read_topas_inp(_inp(tmp_path, "said.inp", text), diagnostics=diags)
    return model, [d for d in diags if d.code == "TOPAS_VALUE_UNSETTLED"]


#: ``(slots with the written number left open, how to read the value)``: every
#: keyword the reader takes an equation for.
_WRITTEN_SLOTS = {
    "occ": (dict(occ="= 1-0.3*k;{}"), lambda m: m.phases[0].sites[2].occupancy, 0.49),
    "beq": (dict(b="beq = 0.25*k;{}"), lambda m: m.phases[0].sites[1].beq, 0.425),
    "x": (dict(ox="= k/10;{}"), lambda m: m.phases[0].sites[2].x, 0.17),
    "u11": (dict(a="u11 = 0.006*k;{} u22 0.01 u33 0.01"),
            lambda m: m.phases[0].sites[0].adps["u11"], 0.0102),
    "ADPs": (dict(a="ADPs {{ = 0.006*k;{} 0.01 0.01 0 0 0 }}"),
             lambda m: m.phases[0].sites[0].adps["u11"], 0.0102),
    "mlz": (dict(a="beq 0.45 mlx 0 mly 0 mlz = 1.5*k;{}"),
            lambda m: m.phases[0].sites[0].moment["mlz"], 2.55),
    "a": (dict(cell="a = 2.3*k;{}"), lambda m: m.phases[0].cell["a"], 3.91),
    "Cubic": (dict(cell="Cubic(= 2.3*k;{})"), lambda m: m.phases[0].cell["b"], 3.91),
    "scale": (dict(cell="a 3.9\n scale = 3e-5*k;{}"),
              lambda m: m.phases[0].scale, 5.1e-5),
    "weight_percent": (dict(cell="a 3.9\n weight_percent = 25*k;{}"),
                       lambda m: m.phases[0].weight_percent, 42.5),
    "lo": (dict(cell="a 3.9\n lam ymin_on_ymax 0.001 la 1 lo = 0.77*k;{} lh 0.5"),
           lambda m: m.wavelength, 1.309),
    "prm": (dict(b="beq = p;"), lambda m: m.phases[0].sites[1].beq, 0.425),
}


@pytest.mark.parametrize("written", ["", ": 0", " : 0", ": 0.9", ": 0.90000`_0.00200"])
@pytest.mark.parametrize("slot", _WRITTEN_SLOTS)
def test_every_slot_reads_the_equation_whatever_is_written_after_it(
        tmp_path, slot, written):
    """#2608: ``occ Ni = 1-0.25;: 0`` read as 0."""
    slots, value, expected = _WRITTEN_SLOTS[slot]
    prms = "prm k 1.7" + (f"\nprm p = 0.25*k;{written}" if slot == "prm" else "")
    model, said = _said(tmp_path, prms, **{
        k: v.format(written) for k, v in slots.items()})
    assert value(model) == pytest.approx(expected, rel=1e-12)
    assert said == []


def test_a_tchz_slot_and_a_radius_read_the_equation_too(tmp_path):
    model, said = _said(tmp_path, "prm k 1.7\nRs = 100*k;: 0\nTCHZ_Peak_Type("
                        "pku, = k/100;: 0, pkv, 0, !pkw, 0.003, !pkx, 0, pky, 0, "
                        "!pkz, 0)")
    assert model.tchz[0].values[0] == pytest.approx(0.017)
    assert model.secondary_radii == [pytest.approx(170.0)]
    assert said == []


def test_a_slot_with_a_written_number_keeps_the_coupling(tmp_path):
    """The equation is read, so what it is tied to comes with it: the refine
    state of an edge written over a refined parameter was lost behind ``: 0``."""
    model, _ = _said(tmp_path, "prm edge 3.9", cell="a = edge;: 3.90000")
    assert model.phases[0].vary["a"] is True


#: An equation this reader cannot evaluate, and what the refusal says stopped it.
_UNREADABLE = [("If(k > 1, 0.9, 0.8)", "it calls If, which this reader does not evaluate"),
               ("0.2 + nowhere", "it names nowhere, which the file does not declare"),
               ("k % 2", "it is arithmetic this reader does not evaluate")]
_ZERO_IS_NO_VALUE = " The 0 after an equation asks TOPAS to write the value there, so it is no value."
_REMEDY = "Write the value as a number in place of the equation, or remove the equation."


def _with_equation(slots, equation, written):
    """``slots`` of :data:`_WRITTEN_SLOTS` with their equation replaced."""
    return {k: re.sub(r"= ?[^;]*;", lambda m: f"= {equation};", v.format(written))
            for k, v in slots.items()}


@pytest.mark.parametrize("equation, why", _UNREADABLE)
@pytest.mark.parametrize("slot", [s for s in _WRITTEN_SLOTS
                                  if s not in ("prm", "weight_percent")] + ["la"])
def test_a_request_the_reader_cannot_answer_refuses(tmp_path, slot, equation, why):
    """Yue, 2026-12-24: "Topas: refuse. Let the user remove/refactor it
    themselves". It read as 0 with a warning. Every keyword that takes the tail
    refuses, with the text it has where nothing stands after the equation."""
    slots = (dict(cell="a 3.9\n lam ymin_on_ymax 0.001 la = k;{} lo 1.5 lh 0.5")
             if slot == "la" else _WRITTEN_SLOTS[slot][0])
    with pytest.raises(TopasInpError) as asked:
        _said(tmp_path, "prm k 1.7", **_with_equation(slots, equation, ": 0"))
    msg = str(asked.value)
    assert "said.inp" in msg and slot.split()[0] in msg
    assert f"Its equation '= {equation};: 0' does not resolve: " in msg
    assert why in msg and _ZERO_IS_NO_VALUE + " Type " in msg
    # a run writes no value for a name nothing declares
    assert ("in TOPAS with `: 0`" in msg) == ("nowhere" not in equation)
    plain = _with_equation(slots, equation, "")
    if slot in ("la", "lo"):
        model, (d,) = _said(tmp_path, "prm k 1.7", **plain)
        assert model.wavelength == (1.5 if slot == "la" else None) and why in d.message
        return
    with pytest.raises(TopasInpError) as bare:
        _said(tmp_path, "prm k 1.7", **plain)
    assert str(bare.value) == msg.replace(_ZERO_IS_NO_VALUE, "").replace(";: 0", ";")


@pytest.mark.parametrize("equation, why", _UNREADABLE)
def test_a_request_behind_a_parameter_refuses_where_it_is_used(tmp_path, equation, why):
    prms = f"prm k 1.7\nprm p = {equation};: 0"
    with pytest.raises(TopasInpError, match="cannot read beq from site line") as err:
        _said(tmp_path, prms, b="beq = 2 p;")
    msg = str(err.value)
    assert why in msg and _ZERO_IS_NO_VALUE + " Type a number where p is declared, or " in msg
    if "nowhere" not in equation:
        assert f"p is declared as 'p = {equation};: 0'" in msg
    # and nowhere else: nothing reads `p`, or TOPAS's own number stands
    model, said = _said(tmp_path, prms)
    assert model.phases[0].sites[1].beq == 0.4 and said == []
    model, said = _said(tmp_path, prms, b="beq = 2 p;: 0.62000")
    assert model.phases[0].sites[1].beq == 0.62 and said == []


@pytest.mark.parametrize("keyword, cell", [
    ("la", "a 3.9\n lam ymin_on_ymax 0.001 la = p; lo 1.5 lh 0.5"),
    ("lo", "a 3.9\n lam ymin_on_ymax 0.001 la 1 lo = 2 p; lh 0.5")])
@pytest.mark.parametrize("through", [False, True])
def test_a_request_behind_a_parameter_is_never_read_as_absent(
        tmp_path, keyword, cell, through):
    """At any depth. With nothing after the equation the structure still reads,
    and the line is said: no model is built from a wavelength line."""
    prms = "prm k 1.7\nprm p = If(k > 1, 0.9, 0.8);: 0"
    if through:
        prms = prms.replace("prm p", "prm r") + "\nprm p = r;"
    with pytest.raises(TopasInpError, match=f"cannot read {keyword} from line") as err:
        _said(tmp_path, prms, cell=cell)
    assert _ZERO_IS_NO_VALUE in str(err.value)
    model, (d,) = _said(tmp_path, prms.replace(": 0", ""), cell=cell)
    assert "it calls If" in d.message
    assert model.wavelength == (1.5 if keyword == "la" else None)


#: A doublet's Kα1 and Kα2, the stronger first as a file writes them.
_DOUBLET = "la 0.66 lo 1.5406 lh 0.5", "la 0.34 lo 1.5444 lh 0.5"


@pytest.mark.parametrize("lines, wavelength, where", [
    (_DOUBLET, 1.5406, None),
    # the reference line's own `lo`
    (("la 0.66 lo Foo(3) lh 0.5", _DOUBLET[1]), None, "0.wavelength"),
    (("la 0.66 lo = 1.5406 lh 0.5", _DOUBLET[1]), None, "0.wavelength"),
    (("la 0.66 lo = If(k > 1, 1.5, 2); lh 0.5", _DOUBLET[1]), None, "0.wavelength"),
    # which line is the stronger
    (("la = If(k > 1, 1, 2); lo 1.5406 lh 0.5", _DOUBLET[1]), None, "0.area"),
    ((_DOUBLET[0], "la Foo(1) lo 1.5444 lh 0.5"), None, "1.area"),
    # neither: one line, a weak line's own `lo`, a marked line
    (("la Foo(1) lo 1.5406 lh 0.5",), 1.5406, "0.area"),
    ((_DOUBLET[0], "la 0.34 lo Foo(1) lh 0.5"), 1.5406, "1.wavelength"),
    (("la Foo(1) lo 1.5406 lo_ref lh 0.5", _DOUBLET[1]), 1.5406, "0.area"),
    ((_DOUBLET[0], "la 0.34 lo Foo(1) lo_ref lh 0.5"), None, "1.wavelength"),
    # stated nowhere is absent, as before
    (("la 0.66 lh 0.5", _DOUBLET[1]), 1.5444, None)])
def test_an_unread_line_never_makes_the_other_line_the_reference(
        tmp_path, lines, wavelength, where):
    """The doublet's Kα1 unread, the reference was its Kα2, 1.5444."""
    model, said = _said(tmp_path, "prm k 1.7\nlam\n" + "\n".join(lines))
    assert model.wavelength == wavelength
    assert [d.where for d in said] == ([[f"emission_lines.{where}"]] if where else [])
    assert all(("`wavelength` is None" in d.message) == (wavelength is None) for d in said)
    assert to_structure(model).phases[0].cell.a.value == 3.9


@pytest.mark.parametrize("prm, equation", [
    ("", "If(k > 1, 90, 80);: 0"), ("prm p = If(k > 1, 90, 80);: 0", "p;"),
    ("", "If(k > 1, 90, 80);"), ("prm p = If(k > 1, 90, 80);", "p;")])
def test_a_weight_percent_with_no_value_is_absent_and_said(tmp_path, prm, equation):
    """No rietx model is built from ``weight_percent``, TOPAS's own answer, so
    the file stays readable and the warning says why the number is missing."""
    model, said = _said(tmp_path, f"prm k 1.7\n{prm}",
                        cell=f"a 3.9 weight_percent = {equation}")
    assert model.phases[0].weight_percent is None
    (d,) = said
    assert f"weight_percent = {equation}" in d.message and "no value" in d.message
    assert d.where == [f"phases.{model.phases[0].name}.weight_percent"]


@pytest.mark.parametrize("card, slot", [
    ("TCHZ_Peak_Type(pku, {}, pkv, 0, !pkw, 0.003, !pkx, 0, pky, 0, !pkz, 0)",
     "TCHZ_Peak_Type's slot 1 value"),
    ("Rs {}", "states an Rs whose value"), ("Radius({})", "states Radius(None,)")])
@pytest.mark.parametrize("through", [False, True])
def test_a_request_in_the_profile_refuses_the_instrument(tmp_path, card, slot, through):
    """The profile and the radius are refused where they are used, as they are
    with nothing after the equation, so the structure still reads."""
    from rietx.io.projects.topas import to_instrument

    equation = "= If(k > 1, 0.9, 0.8);: 0"
    if through and card.startswith("Rs"):
        given = "= p;"
    else:
        given = "p" if through else equation
    text = f"prm k 1.7\nprm p {equation}\n" + card.format(given)
    if not card.startswith("TCHZ"):
        text += ("\nTCHZ_Peak_Type(pku, 0.001, pkv, 0, !pkw, 0.003, !pkx, 0, "
                 "pky, 0, !pkz, 0)")
    model, said = _said(tmp_path, text)
    assert model.phases[0].cell["a"] == 3.9 and said == []
    with pytest.raises(ValueError) as err:
        to_instrument(model, rx.Instrument.bragg_brentano(radiation="CuKa"))
    msg = str(err.value)
    assert "said.inp" in msg and slot in msg and "it calls If, " in msg
    assert equation in msg and _ZERO_IS_NO_VALUE + " " + _REMEDY in msg


def test_a_reason_walks_each_declaration_once(tmp_path):
    """Each parameter names the next twice, so a walk along every path would
    take 2^200 steps, at the read, for a profile the structure does not use."""
    from rietx.io.projects.topas import to_instrument

    n = 200
    chain = "\n".join(f"prm d{i} = d{i + 1} + d{i + 1};" for i in range(n))
    model, _ = _said(tmp_path, f"prm k 1.7\n{chain}\nprm d{n} = If(k > 1, 3, 2);: 0\n"
                     "TCHZ_Peak_Type(pku, d0, pkv, 0, !pkw, 0.003, !pkx, 0, pky, 0, "
                     "!pkz, 0)")
    assert model.phases[0].cell["a"] == 3.9
    with pytest.raises(ValueError, match=f"d{n} is declared as .* it calls If, "):
        to_instrument(model, rx.Instrument.bragg_brentano(radiation="CuKa"))


@pytest.mark.parametrize("prm, edge", [
    ("", "= If(k > 1, 4, 5);: 0"), ("prm p = If(k > 1, 4, 5);: 0\n", "= p;"),
    ("", "= If(k > 1, 4, 5);"), ("prm p = If(k > 1, 4, 5);\n", "= p;")])
def test_a_skipped_block_keeps_the_edge_it_states(tmp_path, prm, edge):
    """A block with no ``space_group`` is not read as a phase, so its equation
    refuses nothing. The edge is still listed: a block that states a cell is one
    `to_structure` does not drop in silence."""
    text = ("prm k 1.7\n" + prm
            + _EQ_PHASE.format(cell="a 3.9", a="", b="", ox="0", occ="1")
            + f'str\n  phase_name "Q"\n  a {edge}\n')
    model = read_topas_inp(_inp(tmp_path, "skipped.inp", text))
    (block,) = model.skipped_blocks
    assert block.cell == {"a": None} and "carrying a cell (a)" in str(block)
    with pytest.raises(TopasInpError, match="carrying a cell"):
        to_structure(model)


@pytest.mark.parametrize("card, cell, typed", [
    ("Cubic(= If(k > 1, 4, 5);)", dict.fromkeys("abc"), "`Cubic(<number>)`"),
    ("Tetragonal(4.1, @ = If(k > 1, 4, 5);: 0)", dict.fromkeys("abc"),
     "`Tetragonal(<number>, <number>)`"),
    ("Cubic(4.15)", dict(a=4.15, b=4.15, c=4.15, al=90, be=90, ga=90), None),
    ("Cubic(Foo(3))", dict.fromkeys("abc"), "`Foo(3)` is a macro call"),
    ("Orthorhombic(4, 5, 6)", dict.fromkeys(("a", "b", "c", "al", "be", "ga")),
     "Type the a/b/c"),
    ("a Foo(3)", {"a": None}, "Type `a <number>`"),
    ("a = 4.15", {"a": None}, "Type `a = 4.15;`"),
    ("a 4.15\n  c Foo(3)", {"a": 4.15, "c": None}, "Type `c <number>`")])
@pytest.mark.parametrize("site", ["", "\n  site A x 0 y 0 z 0 occ Ni 1\n"])
def test_a_skipped_block_keeps_its_cell_in_any_form(tmp_path, card, cell, typed, site):
    """The block was left out in silence, so weight fractions were over the
    phases left. The refusal says what else in the block has to change."""
    text = ("prm k 1.7\n" + _EQ_PHASE.format(cell="a 3.9", a="", b="", ox="0", occ="1")
            + f'str\n  phase_name "Q"\n  {card}{site}\n')
    model = read_topas_inp(_inp(tmp_path, "skipped.inp", text))
    (block,) = model.skipped_blocks
    assert block.cell == cell
    with pytest.raises(TopasInpError, match="carrying a cell") as err:
        to_structure(model)
    msg = str(err.value)
    assert typed in msg if typed else "In a skipped block" not in msg
    if typed:
        line = text.splitlines().index(card.split("\n")[-1] if "\n" in card
                                       else f"  {card}") + 1
        assert f"In a skipped block, line {line}, this reader cannot read" in msg
        assert ("The sites of a skipped block" in msg) == bool(site)


@pytest.mark.parametrize("written, value", [("0.62000", 0.62), ("0.00000", 0.0)])
def test_a_result_topas_wrote_is_read_without_a_word(tmp_path, written, value):
    """``0.00000`` is TOPAS's own spelling of a zero, and no request."""
    model, said = _said(tmp_path, "prm k 1.7", occ=f"= If(k > 1, 0.9, 0.8);: {written}")
    assert model.phases[0].sites[2].occupancy == value
    assert said == []


# ---- a name in an equation is a parameter, whatever keyword it is spelled like

#: Every word a scan for a keyword looks for, read off the reader's own lists.
_KEYWORD_NAMES = sorted(
    {re.sub(r"\(\?i:|\)", "", k) for k in topas._SITE_CHILDREN if "\\" not in k}
    | set(topas._CELL_KEYS) | set(topas._VALUE_KEYWORDS) | set(coverage.PHASE_SCOPE)
    | {"occ", "site", "hat", "Rs", "bkg", "r_wp", "gof", "space_group", "phase_name",
       "str", "xdd", "hkl_Is", "xo_Is", "d_Is", "load", "move_to", "capillary_diameter_mm",
       "neutron_data", "Cubic", "CuKa5", "LP_Factor", "TCHZ_Peak_Type"})

#: A slot of :data:`_EQ_PHASE` with an equation over one name, and what it reads.
_NAMED_IN = {
    "occ": (dict(occ="= {};"), lambda m: m.phases[0].sites[2].occupancy),
    "x": (dict(ox="= {};"), lambda m: m.phases[0].sites[2].x),
    "beq": (dict(b="beq = {};"), lambda m: m.phases[0].sites[1].beq),
    "mlz": (dict(a="beq 0.45 mlx 0 mly 0 mlz = {};"),
            lambda m: m.phases[0].sites[0].moment["mlz"]),
    "scale": (dict(cell="a 3.9 scale = {};"), lambda m: m.phases[0].scale),
    "a": (dict(cell="a = {};"), lambda m: m.phases[0].cell["a"]),
    "lo": (dict(cell="a 3.9\n lam ymin_on_ymax 0.001 la 1 lo = {}; lh 0.5"),
           lambda m: m.wavelength),
}


def _shape(model):
    """What the file states beside the value under test."""
    phase = model.phases[0]
    return ([(s.label, s.species, s.mag_only, s.adps, sorted(s.moment or ()))
             for s in phase.sites], sorted(phase.cell), phase.weight_percent,
            len(model.phases), len(model.emission_lines))


@pytest.mark.parametrize("slot", _NAMED_IN)
def test_a_name_in_an_equation_is_never_a_keyword(tmp_path, slot):
    """``occ Ni = q;`` read as 1.0: the reader took ``q`` for the site keyword.
    The number beside the name is what a keyword would have taken for its
    value."""
    slots, value = _NAMED_IN[slot]

    def read(called):
        return _said(tmp_path, f"prm {called} 0.4", **{
            k: v.format(f"1 - {called} 0.5") for k, v in slots.items()})

    plain, _ = read("plain")
    assert value(plain) == pytest.approx(0.8)
    for name in _KEYWORD_NAMES:
        model, said = read(name)
        assert (value(model), _shape(model), said) == (value(plain), _shape(plain), []), name


@pytest.mark.parametrize("word", ["prm", "local"])
def test_a_declared_name_is_never_the_keyword_of_the_card_above(tmp_path, word):
    text = _EQ_PHASE.format(cell="a 3.9 scale 0.01", a="", b="", ox="0", occ="1")
    plain = read_topas_inp(_inp(tmp_path, "plain.inp", text))
    for name in _KEYWORD_NAMES:
        model = read_topas_inp(_inp(tmp_path, "s.inp", f"{text}  {word} {name} 0.7\n"))
        assert _shape(model) == _shape(plain), name
        assert model.phases[0].scale == 0.01 and model.symbols[name].value == 0.7, name
        assert ([s.beq for s in model.phases[0].sites]
                == [s.beq for s in plain.phases[0].sites]), name


@pytest.mark.parametrize("written, value", [
    ("Ni", 1.0), ("Ni @ q 0.5", 0.5), ("Ni !s 0.5", 0.5), ("Ni\n  scale 0.02", 1.0),
    ("Ni\n  a 3.9", 1.0), ("Ni beq 0.4", 1.0), ("Ni\n  0.5", 0.5)])
def test_an_occupancy_ends_at_the_next_keyword(tmp_path, written, value):
    text = ('str\n  phase_name "P"\n  space_group "P 1"\n  a 3.9\n'
            f"  site A x 0.1 y 0.2 z 0.3 occ {written}\n")
    model = read_topas_inp(_inp(tmp_path, "s.inp", text))
    assert model.phases[0].sites[0].occupancy == value


def test_an_equation_may_break_across_lines(tmp_path):
    model, said = _said(tmp_path, "prm k\n = 1 +\n  0.7;", occ="= 1 -\n 0.3*k;",
                        cell="a =\n 2.3\n *k; scale 0.01")
    phase = model.phases[0]
    assert phase.sites[2].occupancy == pytest.approx(0.49)
    assert phase.cell["a"] == pytest.approx(3.91) and phase.scale == 0.01
    assert said == []


def test_an_equation_with_no_end_does_not_swallow_the_file(tmp_path):
    """The ``;`` is missing on the first card alone, so the cards after it are
    still read."""
    model, _ = _said(tmp_path, "prm k 1.7", cell="a 3.9\n  r_bragg = 2\n  scale 0.01")
    assert model.phases[0].scale == 0.01 and len(model.phases[0].sites) == 3
    model, _ = _said(tmp_path, "", cell="a 3.9\n  r_bragg = 2\n  scale 0.01\n  b 4 max 5;")
    phase = model.phases[0]
    assert (phase.scale, phase.cell["b"]) == (0.01, 4) and len(phase.sites) == 3
    for card in ("b @ 4", "b ! 4", "b eb 4"):
        model, _ = _said(tmp_path, "", cell=f"a 3.9\n  r_bragg = 2\n  {card} max 5;")
        assert model.phases[0].cell["b"] == 4
    model, _ = _said(tmp_path, "", cell="a 3.9\n  r_bragg = 2\n  la 1 lo 1.5 lh 0.5\n"
                     "  c 4 max 5;")
    assert model.wavelength == 1.5
    # an equation that is not whole goes on, whatever its next name is
    model, _ = _said(tmp_path, "prm scale 2", cell="a = 1.9 +\n  scale 1;")
    assert model.phases[0].cell["a"] == 3.9


@pytest.mark.parametrize("cards, where, words", [
    (dict(cell="a 3.9 min = If(k > 1, 3, 2); max 4"), "cell.a.min",
     "states a min for a"),
    (dict(cell="a 3.9 min = Max(3.8, Val - 0.1);: 3.80000 max 4"), "cell.a.min",
     "states a min for a"),
    (dict(occ="q 0.5"), "sites.2.occ", "can be read two ways"),
    (dict(occ="q @ 0.5"), "sites.2.occ", "can be read two ways"),
    (dict(occ="q = 0.5;"), "sites.2.occ", "can be read two ways"),
    (dict(occ="Two(1)"), "sites.2.occ", "a macro this reader does not expand"),
    (dict(occ="!n"), "sites.2.occ", "a name and no number"),
    (dict(occ="n"), "sites.2.occ", "a name and no number")])
def test_a_value_the_reader_goes_on_without_is_said(tmp_path, cards, where, words):
    """A limit is a search window. The occupancies may be stated or not: ``q`` is
    a parameter and a keyword, and ``n`` is a name with no number."""
    model, (d,) = _said(tmp_path, "macro Two(v) { iters v }\nprm k 1.7\nprm q 0.7", **cards)
    assert words in d.message
    assert d.where == [f"phases.{model.phases[0].name}.{where}"]
    assert model.phases[0].sites[2].occupancy == 1.0
    assert ("Type `occ O-2 1` before" in d.suggestion
            or "Type `occ O-2 <number>`" in d.suggestion) == where.endswith("occ")


#: ``slot -> (its cards with the value left open, the keyword to type)``.
_STATED_SLOTS = {
    "occ": (dict(occ="{}"), "occ {species}"), "x": (dict(ox="{}"), "x"),
    "beq": (dict(b="beq {}"), "beq"), "u11": (dict(a="u11 {} u22 0.01 u33 0.01"), "u11"),
    "mlz": (dict(a="beq 0.45 mlx 0 mly 0 mlz {}"), "mlz"),
    "scale": (dict(cell="a 3.9\n  scale {}"), "scale"),
    "a": (dict(cell="a {}"), "a"), "be": (dict(cell="a 3.9 be {}"), "be")}


@pytest.mark.parametrize("written, why, typed", [
    ("Half(1)", "`Half(1)` is a macro call", "<number>"),
    ("@ Half(Two(1))", "`Half(Two(1))` is a macro call", "@ <number>"),
    ("n1 Half(1)", "`Half(1)` is a macro call", "n1 <number>"),
    ("Bare", "`Bare` is a macro,", "<number>"),
    ("k", "`k` is a parameter the file declares", "= k;"),
    ("w", "`w` is a parameter the file declares", "= w;"),
    ("= 0.5", "has no `;`", "= 0.5;"), ("@ n = 0.5", "has no `;`", "@ n = 0.5;"),
    ("n = 0.5", "has no `;`", "n = 0.5;"),
    ("= 0.5 beq = k;", "has no `;`", "= 0.5;"),
    ("= 0.5 k", "has no `;`", None), ("= k - 1", "has no `;`", None),
    ("= ;", "equation is empty", "<number>"),
    ("If(k > 1, 2, 3)", "no `=` before it", "<number>"),
    ("= If(k > 1, 2, 3);", "it calls If", "<number>")])
@pytest.mark.parametrize("slot", _STATED_SLOTS)
def test_a_stated_value_in_a_form_the_reader_cannot_read_refuses(
        tmp_path, slot, written, why, typed):
    """Yue, 2026-12-26: "Use your best judgment based on anticipating what
    callers would need." An occupancy read as 1.0 and a scale as 1e-4 here. The
    message says what stopped it and what to type, and guesses no value."""
    cards, keyword = _STATED_SLOTS[slot]
    prms = "macro Bare { 0.5 }\nprm k 1.7\nprm w = If(k > 1, 2, 3);\n"
    with pytest.raises(TopasInpError) as err:
        _said(tmp_path, prms, **{key: v.format(written) for key, v in cards.items()})
    msg = str(err.value)
    species = re.search(r"species '([^']+)'", msg)
    keyword = keyword.format(species=species and species[1])
    lines = (tmp_path / "said.inp").read_text(encoding="utf-8").splitlines()
    line = int(re.search(r"said\.inp:(\d+): ", msg)[1])
    assert f"{keyword} {written}" in lines[line - 1] and why in msg
    assert (f"Type `{keyword} {typed}`" if typed else "Type the `;`") in msg


@pytest.mark.parametrize("macro, cards, states", [
    ("macro M(v) { beq v }", dict(b="M(0.4)"), "beq"),
    ("macro I(v) { beq v }\nmacro M(v) { I(v) }", dict(b="M(0.4)"), "beq"),
    ("macro M(u) { ADPs { u u u 0 0 0 } }", dict(b="M(0.01)"), "ADPs"),
    ("macro M { u11 0.01 u22 0.01 u33 0.01 }", dict(b="M"), "ADPs"),
    ("macro M(v) { occ Co v }", dict(occ="0.5 M(0.5)"), "occ"),
    ("macro M(v) { scale v }", dict(cell="a 3.9\n  M(0.02)"), "scale"),
    ("macro M(v) { b v }", dict(cell="a 3.9\n  M(4.2)"), "b"),
    ("macro M(v) { Hexagonal(v, 5) }", dict(cell="M(3)"), "a`, `b`, `c`, `al`, `be`, `ga"),
    ("macro Cubic_(p, v) { a p v }", dict(cell="Cubic_(lp, 3.9)"), "a"),
    ("macro M(v) { mlz v }", dict(b="beq 0.4 M(2)"), "mlz"),
    ("macro M(u, v) { min_r v }\nmacro M(v) { beq v }", dict(b="M(0.4)"), "beq"),
    ("macro M(l, v) { site l x v y 0 z 0 occ Ni 1 beq 1 }",
     dict(cell="a 3.9\n  M(N9, 0.5)"), "site")])
def test_a_card_stated_in_a_macro_of_the_files_refuses(tmp_path, macro, cards, states):
    """The value took its default, and an atom went missing, with no word."""
    with pytest.raises(TopasInpError, match=f"which states `{states}`") as err:
        _said(tmp_path, macro, **cards)
    assert "Type the macro's body in place of the call" in str(err.value)


@pytest.mark.parametrize("macro", [
    # defined twice, and the one called states nothing; called by no argument
    "macro M(v) { beq v scale v }\nmacro M(v, w) { min_r v }",
    "macro B(v) { beq v }\nmacro A(v) { beq v }", "macro B(u, v, w) { scale u }",
    "macro M(a, scale) { prm b1 a prm q1 scale }",      # the names of arguments
    "macro M(v, w) { local b v min_r w }", "macro M(v, w) { prm !q = v + w; }"])
def test_a_macro_that_states_no_card_of_the_model_is_let_be(tmp_path, macro):
    model, said = _said(tmp_path, macro, cell="a 3.9\n  M(1, 2)", b="M(3, 4)")
    assert model.phases[0].cell == {"a": 3.9} and model.phases[0].scale is None


@pytest.mark.parametrize("cell", ["Cubic(5.4)", "a 5.4"])
@pytest.mark.parametrize("macro, call", [
    ("macro Cubic(cv) { a cv b = Get(a); c = Get(a); }", ""),
    ('macro Imp(aa) { hkl_Is space_group "Fm-3m" a aa b 4 scale 1 }', "Imp(3.9)"),
    ("macro SH { load sh_Cij_prm { y00 1 } }", "SH"), ("macro SH { do_errors }", "SH"),
    ("macro Foo(p, q) { lor_fwhm = p q; }\nprm scale 2", "Foo(Get(a), scale)")])
def test_a_macro_of_the_files_that_hides_nothing_reads_as_before(tmp_path, macro, call, cell):
    """The file's own ``Cubic``, a macro that opens another block, and one below
    an ``occ`` with no value."""
    text = (macro + '\nstr\n  phase_name "P"\n  space_group "Fm-3m"\n  ' + cell
            + "\n  site A x 0 y 0 z 0 occ Ni\n" + call + "\n")
    said = []
    model = read_topas_inp(_inp(tmp_path, "own.inp", text), diagnostics=said)
    assert model.phases[0].cell["a"] == 5.4 and model.phases[0].scale is None
    assert model.phases[0].sites[0].occupancy == 1.0
    assert "TOPAS_VALUE_UNSETTLED" not in {d.code for d in said}


def test_a_phase_stated_in_a_macro_of_the_files_refuses(tmp_path):
    """It was left out, so weight fractions were over the phases left."""
    with pytest.raises(TopasInpError, match="cannot read a phase from line: 'Next'"):
        _said(tmp_path, 'macro Next { xdd "e.xy" bkg 1 str space_group "P1" a 3 }\nNext')


@pytest.mark.parametrize("body, what", [("a 5 b 5 c 5", "a, b, c"),
                                        ("site A x 0 y 0 z 0 occ Ni 1", "site")])
def test_a_skipped_block_that_states_itself_in_a_macro_is_not_dropped(tmp_path, body, what):
    text = (f"macro Cc {{ {body} }}\n" + _EQ_PHASE.format(cell="a 3.9", a="", b="",
                                                         ox="0", occ="1") + "str\n  Cc\n")
    model = read_topas_inp(_inp(tmp_path, "skipped.inp", text))
    with pytest.raises(TopasInpError, match=f"cannot read {what} from line: 'Cc'"):
        to_structure(model)


@pytest.mark.parametrize("after", ["x 0.25 y 0.25 z 0.25", "min 0 max 1"])
def test_a_coordinate_or_a_limit_after_the_species_is_no_occupancy(tmp_path, after):
    """The 0.25 was read as the x and as the occupancy."""
    model, said = _said(tmp_path, "", occ=after)
    assert model.phases[0].sites[2].occupancy == 1.0 and said == []


def test_a_cell_macro_takes_an_equation_with_parentheses(tmp_path):
    model, said = _said(tmp_path, "", cell="Tetragonal(= Sqrt(16);, @ 5.1)")
    assert [model.phases[0].cell[k] for k in "abc"] == [4.0, 4.0, 5.1] and said == []


def test_a_number_after_a_flag_and_a_keyword_is_the_keywords(tmp_path):
    """The one 0.4 was read as the occupancy and the B."""
    with pytest.raises(TopasInpError, match="No number stands between `@` and `beq`"):
        _said(tmp_path, "", occ="@ beq 0.4")


def test_every_unread_value_is_in_one_error(tmp_path):
    """A caller mends the file once: every value, in the order of the file, each
    with its line, and the block `to_structure` would refuse next."""
    text = ("prm k 1.7\n" + _EQ_PHASE.format(
        cell="a 3.9 b Foo(3) c = Get(b);\n  scale = 0.5", a="beq Foo(1)", b="",
        ox="= If(k > 1, 0, 1);", occ="Half(1)")
        + 'str\n  phase_name "Q"\n  a Foo(4)\n')
    with pytest.raises(TopasInpError) as err:
        read_topas_inp(_inp(tmp_path, "many.inp", text))
    head, *items = str(err.value).split("\n")
    assert "cannot read 5 values" in head
    lines = text.splitlines()
    found = [re.match(r"\d\. line (\d+): .*?: cannot read (\S+) ", i) for i in items[:5]]
    assert [m[2] for m in found] == ["b", "scale", "beq", "x", "occ"]    # and no `c`
    assert [("b Foo", "scale =", "beq Foo", "x = If", "Half")[i] in lines[int(m[1]) - 1]
            for i, m in enumerate(found)] == [True] * 5
    assert "to_structure would then refuse" in items[5] and "Foo(4)" in items[6]
    assert "in TOPAS with `: 0`" in items[7] and len(items) == 8


def test_a_long_refusal_lists_the_lines_of_the_rest(tmp_path):
    """A public tutorial places its 74 sites through macros of its own. A value
    of another kind is still named in full."""
    site = "  site A{} x 0 y 0 z 0 occ Ni Foo({})\n"
    text = ('str\n  phase_name "P"\n  space_group "P 1"\n  a 3.9\n'
            + "".join(site.format(i, i) for i in range(30))
            + "  site B x 0 y 0 z 0 occ Ni 1 beq Foo(1)\n")
    with pytest.raises(TopasInpError) as err:
        read_topas_inp(_inp(tmp_path, "long.inp", text))
    msg = str(err.value)
    assert "cannot read 31 values" in msg and "\n20. line 24: " in msg
    assert "\n31. line 35: P: cannot read beq" in msg
    assert msg.endswith("\nand 10 more of the same kinds, on lines "
                        + ", ".join(map(str, range(25, 35))) + ".")


@pytest.mark.parametrize("before, numbered", [
    ("prm q =\n 1 +\n 2;\n", True),       # joined into one line by the reader
    ("prm q =\n 1 +\n 2;\n" + 'str\n  phase_name "B"\n  space_group "P 1"\n'
     "  a 4\n  scale Foo(3)\n", False)])
def test_a_refusal_never_names_the_wrong_line(tmp_path, before, numbered):
    """Lines the reader joins shift the count, so a line is then known by its
    text, and one the file holds twice has no number."""
    text = before + 'str\n  phase_name "P"\n  space_group "P 1"\n  a 3.9\n  scale Foo(3)\n'
    with pytest.raises(TopasInpError) as err:
        read_topas_inp(_inp(tmp_path, "s.inp", text))
    msg = str(err.value)
    assert (f"s.inp:{len(text.splitlines())}: " in msg) == numbered
    assert re.search(r"\bline \d", msg) is None


def test_a_card_after_an_unquoted_name_is_still_read(tmp_path):
    """The unquoted value runs to the next card and hides none."""
    site = "  site A x 0.1 y 0.2 z 0.3 occ Ni 1\n"
    model = read_topas_inp(_inp(
        tmp_path, "s.inp", "str phase_name Foo space_group P1\n  a 3.9\n" + site
        + 'str\n  space_group "P 1"\n  phase_name Bar prm q 0.02 scale = q;\n  a 4\n'
        + site))
    assert model.skipped_blocks == []
    assert [(p.space_group, p.scale) for p in model.phases] == [("P1", None), ("P 1", 0.02)]


@pytest.mark.parametrize("after", ["", "ADPs_Keep_PD", "Keep_Atom_Within_Box(2)",
                                   "A1(x1, 0.1)", "q 0.5", "beq 0.4"])
def test_an_occupancy_left_out_is_one_without_a_word(tmp_path, after):
    """The word after the species is the site's own macro, and no occupancy."""
    model, said = _said(tmp_path, "", occ=after)
    assert model.phases[0].sites[2].occupancy == 1.0 and said == []
    assert not {"beq", "q"} & set(model.symbols)       # nor is it a declaration


@pytest.mark.parametrize("line, limits", [
    ("a 3.9 min 3.8 max 4", {"a": (3.8, 4.0)}),
    ("a 3.9 min = 0.5*6; max = 2*2;", {"a": (3.0, 4.0)}),
    ("a @ 3.9`_0.001 max 4", {"a": (None, 4.0)}),
    ("a 3.9 b 4.1 min 4 max 4.2", {"b": (4.0, 4.2)}),
    ("a 3.9 min 3.8; max 4;", {"a": (3.8, 4.0)}),
    ("a 3.9 min = 1.9*2;: 3.80000 max = 2*2;: 0", {"a": (3.8, 4.0)}),
    ("a 3.9 min = If(1 > 2, 3, 3.8);: 3.80000 max 4", {"a": (3.8, 4.0)}),
    ("a 3.9\n  prm q 0.5 min 0 max 1", {}),
    ("a 3.9 local q = 0.5; min 0 max 1", {}),
    ("a 3.9 min = Val - 0.1; max = Val + 0.1;", {}),
    ("a 3.9 min = Val - 0.1;: 3.80000 max = 1.01 Val;: 3.93900", {})])
def test_a_limit_belongs_to_the_edge_before_it(tmp_path, line, limits):
    """``0.5*6`` read as 0.5, and ``a`` took the limits of ``b``."""
    model, said = _said(tmp_path, "", cell=line)
    assert model.phases[0].cell_limits == limits and said == []


EDITS = [
    ("prm !w 0.5\nexisting_prm w = 0.25;", 0.25),                      # #2609
    # § 2.11's own example, worked there to 6
    ("local w 1\nexisting_prm w += 1;\nexisting_prm w /= 2;\n"
     "existing_prm w = 3 (w + 1);", 6.0),
    ("prm !w 0.5\nexisting_prm w -= 0.2;", 0.3),
    ("prm !w 0.5\nexisting_prm w *= 0.5;", 0.25),
    ("prm !w 0.5\nexisting_prm w = 0.5w;", 0.25),                       # no space
    ("prm !w 0.5\nexisting_prm w ^= 2;", 0.25),
    ("prm !w -0.5\nexisting_prm w ^= 2;", 0.25),
    ("prm !k 0.1\nprm w = 3 k;: 0.30000\nexisting_prm w += k;", 0.4),
    # an edit of what an equation names, on either side of the equation
    ("prm !k 0.1\nprm w = 3 k;\nexisting_prm k = 0.2;", 0.6),
    ("prm !k 0.1\nexisting_prm k = 0.2;\nprm w = 3 k;", 0.6),
    ("prm !k 0.1\nprm !w 0.5\nexisting_prm k = 0.2;\nexisting_prm w = 2 k;", 0.4),
]


@pytest.mark.parametrize("inside", [False, True])
@pytest.mark.parametrize("prms, expected", EDITS)
def test_existing_prm_edits_apply_in_file_order(tmp_path, prms, expected, inside):
    slots = dict(b="beq = w;")
    model, said = _said(tmp_path, "" if inside else prms, **(
        dict(slots, cell="a 3.9\n" + prms) if inside else slots))
    assert model.phases[0].sites[1].beq == pytest.approx(expected, rel=1e-12)
    assert said == []


@pytest.mark.parametrize("prms, refined", [
    ("prm w 0.5\nexisting_prm w = 0.25;", True),
    ("prm !w 0.5\nexisting_prm w = 0.25;", False),
    ("prm !k 0.5\nprm w 0.5\nexisting_prm w = k;", None),      # now dependent
])
def test_an_edited_parameter_keeps_its_refine_state(tmp_path, prms, refined):
    model, _ = _said(tmp_path, prms, b="beq = w;")
    assert model.symbols["w"].vary is refined


@pytest.mark.parametrize("prms, slots, why", [
    ("prm !w 0.5\nexisting_prm w = If(w > 1, 1, 0);", {}, "does not evaluate"),
    ("prm !w 0.5\nexisting_prm w min 0;", {}, "not a form this reader parses"),
    ("prm !w 0.5\nif Prm_There(w) { existing_prm w = 0.25; }", {}, "a loop or a condition"),
    ("macro Edit { existing_prm w = 0.25; }\nprm !w 0.5\nEdit", {}, "the macro Edit"),
    # the parameter edited is the macro's argument, or the macro is another's
    ("macro Set(v) { existing_prm v = 0.25; }\nprm !w 0.5\nSet(w)", {}, "the macro Set"),
    ("macro By(v) { existing_prm w *= 2v; }\nprm !w 0.5\nBy(1.5)", {},
     "`existing_prm w *= 2 1.5;` stands in the macro By"),
    ("macro In(v) { existing_prm v = 0.25; }\nmacro Out(u) { In(u) }\n"
     "prm !w 0.5\nOut(w)", {}, "the macro In"),
    # `+=` rests on w's own equation, as `w = w + 1` does
    ("prm !k 1\nprm w = 0.1 k;\nexisting_prm w += 1;\nexisting_prm k = 5;", {},
     "names k, which is edited further down"),
    ("prm !w 0.5\nprm !k 2\nexisting_prm w *= k;\nexisting_prm k = 3;", {},
     "names k, which is edited further down"),
    ("existing_prm w = 0.25;", dict(b="beq w 0.5"), "no `prm` or `local` declares"),
    ("prm !w 0.5\nlocal w 0.6\nexisting_prm w = 0.25;", {}, "more than one value"),
])
def test_an_edit_the_reader_cannot_follow_is_said(tmp_path, prms, slots, why):
    """The declared value is kept, and every slot resting on it is named."""
    model, said = _said(tmp_path, prms, **{"b": "beq = w;", **slots})
    assert model.phases[0].sites[1].beq == 0.5
    (one,) = said
    assert why in one.message and "w was read as 0.5" in one.message
    assert one.where == ["phases.ABO3.sites.1.beq"]


def test_the_number_topas_wrote_settles_an_edit_not_applied(tmp_path):
    """TOPAS ran the edit, so its number after the equation is the value, in a
    slot and through a declaration."""
    prms = "prm !w 0.5\nif 1 { existing_prm w = 0.25; }"
    model, said = _said(tmp_path, prms, b="beq = w;: 0.25000")
    assert model.phases[0].sites[1].beq == 0.25 and said == []
    model, said = _said(tmp_path, prms + "\nprm p = 2 w;: 0.50000", b="beq = p/2;")
    assert model.phases[0].sites[1].beq == 0.25 and said == []


def test_a_name_before_a_parenthesis_is_a_factor(tmp_path):
    """``edge (1 + 0.3)`` is a product and no call, so the edge keeps the refine
    state of ``edge``, and a parameter with two values is still named."""
    model, _ = _said(tmp_path, "prm edge 3", cell="a = edge (1 + 0.3);")
    assert model.phases[0].cell["a"] == pytest.approx(3.9)
    assert model.phases[0].vary["a"] is True
    _, (one,) = _said(tmp_path, "prm !k 1.7\nlocal k 1.8", b="beq = k (1 + 1);")
    assert "k has more than one value" in one.message


@pytest.mark.parametrize("written", ["", ": 5.51543"])
@pytest.mark.parametrize("equation, value", [
    ("Sqrt(2) ap", 3.9 * 2 ** 0.5), ("ap Sqrt(2)", 3.9 * 2 ** 0.5),
    ("ap*Sqrt(2)", 3.9 * 2 ** 0.5), ("Abs(0 - 1.6) + ap", 5.5),
    ("ap(1 + 0.5)", 5.85)])
def test_a_cell_edge_reads_the_functions_of_its_equation(
        tmp_path, equation, value, written):
    """The cell scan blanks a macro's arguments, and ``Sqrt(2)`` is no macro:
    with it blanked, ``a = Sqrt(2) ap;`` read as ``ap``."""
    model, said = _said(tmp_path, "prm ap 3.9", cell=f"a = {equation};{written}")
    phase = model.phases[0]
    assert phase.cell["a"] == pytest.approx(value, rel=1e-12)
    assert phase.stated["a"].value == phase.cell["a"]
    assert phase.vary["a"] is True and said == []


@pytest.mark.parametrize("card", [
    "TCHZ_Peak_Type(pku, w, pkv, 0, !pkw, 0.003, !pkx, 0, pky, 0, !pkz, 0)",
    "Radius(w)"])
def test_a_macro_argument_naming_an_unsettled_parameter_is_said(tmp_path, card):
    """A bare name is read without :func:`_read_tail`, and is no less in doubt."""
    _, (one,) = _said(tmp_path, "prm !w 0.5\nif 1 { existing_prm w = 0.25; }\n" + card)
    assert "w was read as 0.5" in one.message
    _, said = _said(tmp_path, "prm !w 0.5\nexisting_prm w = 0.25;\n" + card)
    assert said == []


def test_an_edit_nothing_reads_is_not_said(tmp_path):
    """A loop counter is edited in most multi-pattern files."""
    _, said = _said(tmp_path, "prm !i 0\nif 1 { existing_prm i += 1; }")
    assert said == []


def test_an_edit_inside_a_phase_is_not_a_cell_line(tmp_path):
    """``existing_prm a = 1.5;`` states no ``a`` edge."""
    model, _ = _said(tmp_path, "", cell="local a 1\nexisting_prm a = 1.5;\na 3.9",
                     b="beq = a;")
    assert model.phases[0].cell["a"] == 3.9
    assert model.phases[0].sites[1].beq == 1.5


def test_a_parameter_with_several_values_is_not_read_in_silence(tmp_path):
    """§ 2.7: a ``local`` has a value per phase, and this reader has one table.
    TOPAS's written number says which it was; without one the value is said."""
    prms = "local w 0.5"
    cell = "a 3.9\nlocal w 0.6"
    model, said = _said(tmp_path, prms, cell=cell, b="beq = w;: 0.60000")
    assert model.phases[0].sites[1].beq == 0.6 and said == []
    for written in ("", ": 0"):
        model, (one,) = _said(tmp_path, prms, cell=cell, b=f"beq = w;{written}")
        assert "w has more than one value" in one.message
        assert one.where == ["phases.ABO3.sites.1.beq"]


def test_two_values_side_by_side_in_a_macro_are_no_product(tmp_path):
    """Juxtaposition is a product in an equation, and only there."""
    model, _ = _said(tmp_path, "prm k 1.7\nTCHZ_Peak_Type(pku, 0.004 k, pkv, 0, "
                     "!pkw, 0.003, !pkx, 0, pky, 0, !pkz, 0)")
    assert model.tchz[0].values[0] is None


@pytest.mark.parametrize("expr, explicit", [
    ("2 a1", "2* a1"), ("3 (a + 1)", "3* (a + 1)"), ("(a) (b)", "(a)* (b)"),
    ("a - b", "a - b"), ("2*Sin(a) b", "2*Sin(a)* b"), ("Get(a)", "Get(a)")])
def test_explicit_products(expr, explicit):
    from rietx.io.projects.topas_tof import explicit_products

    assert explicit_products(expr) == explicit


def test_a_tie_is_read_through_a_juxtaposed_product():
    from rietx.io.projects.topas_ties import affine_of

    assert affine_of("2 a1 + 3 (b - 1)") == ({"a1": 2.0, "b": 3.0}, -3.0)
    assert affine_of("2 Pi a1 + Pi") == ({"a1": 2 * math.pi}, math.pi)


# ---- a number with nothing after its point (`1.e-3`, `5.`)

#: ``(spelling, value, refined)``. A write-back backtick means refined.
_POINTS = [("1.e-3", 0.001, None), ("5.E+2", 500.0, None), ("5.", 5.0, None),
           (".5e-3", 0.0005, None), ("-1.e-3", -0.001, None),
           ("1.e-3_2.e-4", 0.001, None), ("1.e-3`", 0.001, True),
           ("1.e-3`_2.e-4", 0.001, True), ("5.`_0.1", 5.0, True),
           ("@ 1.e-3", 0.001, True), ("! 1.e-3", 0.001, False),
           ("=nowhere;: 5.e-3`", 0.005, True), ("=2 1.e-3;: 7.e0", 0.002, None)]

#: ``(slots with the number left open, the value, its flag)``.
_POINT_SLOTS = {
    "occ": (dict(occ="{}"), lambda m: m.phases[0].sites[2].occupancy,
            lambda m: m.phases[0].sites[2].vary.get("occ")),
    "beq": (dict(b="beq {}"), lambda m: m.phases[0].sites[1].beq,
            lambda m: m.phases[0].sites[1].vary.get("beq")),
    "x": (dict(ox="{}"), lambda m: m.phases[0].sites[2].x,
          lambda m: m.phases[0].sites[2].vary.get("x")),
    "u11": (dict(a="u11 {} u22 1.e-2 u33 1.e-2"),
            lambda m: m.phases[0].sites[0].adps["u11"],
            lambda m: m.phases[0].sites[0].vary.get("u11")),
    "ADPs": (dict(a="ADPs {{ {} 1.e-2 1.e-2 0. 0. 0. }}"),
             lambda m: m.phases[0].sites[0].adps["u11"],
             lambda m: m.phases[0].sites[0].vary.get("u11")),
    "scale": (dict(cell="a 3.9\n scale {}"), lambda m: m.phases[0].scale,
              lambda m: m.phases[0].vary.get("scale")),
}


@pytest.mark.parametrize("spelling, value, refined", _POINTS)
@pytest.mark.parametrize("slot", _POINT_SLOTS)
def test_a_number_needs_no_digit_after_its_point(tmp_path, slot, spelling, value,
                                                 refined):
    """``scale 1.e-3`` read as 1.0, and ``5.`` followed by a backtick lost the
    refine flag the backtick states."""
    slots, read, flag = _POINT_SLOTS[slot]
    model, said = _said(tmp_path, "", **{k: v.format(spelling) for k, v in slots.items()})
    assert read(model) == pytest.approx(value, rel=1e-14)
    assert flag(model) is refined
    assert said == []


def test_every_other_place_a_number_stands_takes_one(tmp_path):
    model, said = _said(
        tmp_path, "r_wp 8.e0 gof 15.e-1\nprm !p 2.e-1\nprm r 3.\nprm s 4.e-1`_1.e-2\n"
        "LP_Factor(264.e-1)\nRs 2.e2\nbkg @ 1.e2 2.`_1.e0 3.\n"
        "TCHZ_Peak_Type(pku, 1.e-3, !pkv, -2.e-3`_1.e-4, !pkw, 3., pkx, 0., "
        "!pky, =1.e-3;, !pkz, 0)",
        cell="a 39.e-1 min 3.e0 max 4.\n lam ymin_on_ymax 1.e-3 la 1.e0 lo 15.e-1 "
             "lh 0.1 la 5.e-1 lo 16.e-1 lh 0.1",
        occ="0.5 min 0. max 1.")
    assert (model.r_wp, model.gof, model.lp_factor) == (8.0, 1.5, 26.4)
    assert model.secondary_radii == [200.0]
    assert model.background_terms == 3 and model.background_refined is True
    assert {n: (r.value, r.vary) for n, r in model.symbols.items()
            if n in ("p", "r", "s")} == {
        "p": (0.2, False), "r": (3.0, True), "s": (0.4, True)}
    assert model.tchz[0].values == (0.001, -0.002, 3.0, 0.0, 0.001, 0.0)
    assert model.phases[0].cell["a"] == 3.9
    assert model.phases[0].cell_limits["a"] == (3.0, 4.0)
    assert [(ln.area, ln.wavelength) for ln in model.emission_lines] == [
        (1.0, 1.5), (0.5, 1.6)]
    assert model.wavelength == 1.5 and said == []


def test_a_lattice_and_a_coordinate_macro_take_one(tmp_path):
    model, _ = _said(tmp_path, "", cell="Cubic(@ 39.e-1`_1.e-4)")
    assert model.phases[0].cell["b"] == 3.9 and model.phases[0].vary["b"] is True
    text = _EQ_PHASE.format(cell="a 3.9", a="beq 0.45", b="beq 0.4", ox="0",
                            occ="1").replace("x 0 ", "A1(!n, 25.e-2) ", 1)
    site = read_topas_inp(_inp(tmp_path, "a1.inp", text)).phases[0].sites[0]
    assert (site.x, site.vary["x"]) == (0.25, False)


@pytest.mark.parametrize("card, value", [
    ("scale 1.\n exclude 1 2", 1.0), ("scale 1.\n e1 2", 1.0),
    ("scale 1.e", 1.0), ("scale 1.exclude 1 2", 1.0), ("scale 1. e-3", 1.0),
    ("scale 2.beq 3", 2.0), ("scale 1.2.3", 1.2)])
def test_a_point_takes_no_letter_after_it(tmp_path, card, value):
    """An ``e`` is an exponent only where digits follow it with no space."""
    model, _ = _said(tmp_path, "", cell="a 3.9\n " + card)
    assert model.phases[0].scale == value


def test_a_background_list_ends_at_the_keyword_after_a_point(tmp_path):
    model, _ = _said(tmp_path, "bkg @ 1. 2.\nexclude 1 2")
    assert model.background_terms == 2


@pytest.mark.parametrize("expr, names", [
    ("1.e-3 k", {"k"}), ("1.E5 + e", {"e"}), ("4.8e-5", set()), ("2.a", {"a"}),
    ("2.e k", {"e", "k"}), ("e3 + 1.e3", {"e3"})])
def test_an_exponent_is_no_name(expr, names):
    """``prm e 7`` beside ``= 1.e-3;`` was a reference to ``e``."""
    from rietx.io.projects.topas import _named

    assert _named(expr) == names


def test_a_parameter_called_e_is_not_found_in_a_number(tmp_path):
    model, _ = _said(tmp_path, "prm e 0.5\nprm !w = 1.e-1;\nexisting_prm e = e + 1.e-1;",
                     b="beq = 1.e-1 e;")
    assert model.phases[0].sites[1].beq == pytest.approx(0.06, rel=1e-12)
    assert model.symbols["w"].refs == ()


def test_a_tie_through_a_bare_point_keeps_its_coefficient():
    from rietx.io.projects.topas_ties import affine_of

    assert affine_of("1.e-1 a1 + 2.") == ({"a1": 0.1}, 2.0)
