"""Site orbits are group-theoretic, and the two ways they used to go quiet.

An orbit length is |G| / |stabiliser| — a divisor of the group order — not a
count of how many images survived a pairwise comparison.  The greedy dedup this
replaced had no such invariant, and returned 22 and 30 under a group of order
36 (issue #215).  A bare origin-ambiguous H-M symbol picks a setting that
changes site multiplicities, and said nothing (issue #217).  Both are wrong
*compositions* rather than wrong fits: Rwp does not move, ZMV and every weight
fraction do.

The β-rhombohedral-boron case that issue #215 measured is reproduced by the
float that bit it, not by the ICSD file it came from — the coordinates are the
mechanism and the file is licensed data.  ``B11_SHAPE`` is a five-decimal x/y
pair of an 18h-type site whose ``y − 2x`` lands at ``1.0000000000000286e-04``,
just over a strict ``1e-4``, exactly as B11's does.
"""

from __future__ import annotations

import math

import gemmi
import numpy as np
import pytest

from rietx.crystallography.symmetry import (
    SITE_TOL,
    as_group,
    expand_orbit,
    expand_positions,
    get_spacegroup,
    setting_alternatives,
    site_orbit,
    site_stabilizer_indices,
    site_twin_merge,
    snap_diagnostics,
)
from rietx.crystallography.wyckoff import site_constraints
from rietx.refine import _symmetry_silence_diagnostics
from rietx.schemas.common import Parameter as P
from rietx.schemas.structure import Atom, Cell, Phase, Structure
from tests.space_group_sample import TRAP_SAMPLE

#: An 18h-type site of ``R -3 m:H``: y = 2x, |G| = 36, so 18 or 36 and nothing
#: else.  The z is arbitrary and free.
R3M_X, R3M_Z = 0.05620, 0.32670

#: x and y as a five-decimal file writes them, differing from y = 2x by the
#: same float ICSD 18318's B11 site does.
B11_SHAPE = (0.05620, 0.11250, 0.32670)


def test_b11_shape_is_the_float_that_bit() -> None:
    """The reproduction is pinned to the arithmetic, not to a data file."""
    x, y, _ = B11_SHAPE
    assert y - 2 * x == pytest.approx(1e-4, rel=1e-12)
    assert y - 2 * x > 1e-4          # a strict `<` tolerance excludes it


@pytest.mark.parametrize("offset", [-1.2e-4, -1.0e-4, -8e-5, 0.0,
                                    8e-5, 1.0e-4, 1.2e-4])
def test_orbit_is_always_a_divisor_of_the_group_order(offset: float) -> None:
    """Sweeping across the tolerance prints only 18 or 36 — never 22 or 30."""
    sg = get_spacegroup("R -3 m:H")
    n = len(expand_positions(sg, np.array([R3M_X, 2 * R3M_X + offset, R3M_Z])))
    assert n in (18, 36), f"orbit {n} is not a possible multiplicity under |G|=36"
    assert len(sg.operations()) % n == 0


def test_the_tolerance_boundary_is_inclusive() -> None:
    """A deviation *at* 1e-4 is within it; which side of `<` is fp, not physics."""
    sg = get_spacegroup("R -3 m:H")
    assert len(expand_positions(sg, np.array(B11_SHAPE))) == 18
    orbit = site_orbit(sg, np.array(B11_SHAPE))
    assert orbit.multiplicity == 18
    assert orbit.shift == pytest.approx(5e-5, rel=1e-6)
    # snapped exactly onto y = 2x, and only along the forbidden direction
    assert orbit.position[1] - 2 * orbit.position[0] == pytest.approx(0.0, abs=1e-15)
    assert orbit.position[2] == R3M_Z


def test_a_site_on_its_special_position_is_not_moved() -> None:
    """Bit-identical for a structure whose orbits were already right."""
    sg = get_spacegroup("R -3 m:H")
    xyz = np.array([R3M_X, 2 * R3M_X, R3M_Z])
    orbit = site_orbit(sg, xyz)
    assert orbit.shift == 0.0
    assert orbit.multiplicity == 18
    assert np.array_equal(orbit.position, xyz % 1.0)
    assert np.array_equal(orbit.images[0], xyz % 1.0)


def test_a_general_position_takes_the_whole_group_untouched() -> None:
    sg = get_spacegroup("R -3 m:H")
    xyz = np.array([0.1234, 0.5678, 0.9137])
    orbit = site_orbit(sg, xyz)
    assert orbit.multiplicity == len(sg.operations()) == 36
    assert orbit.shift == 0.0
    assert len(orbit.stabilizer) == 1
    assert np.array_equal(orbit.position, xyz)


def test_orbit_does_not_depend_on_operation_order() -> None:
    """The old failure mode: a partition that followed gemmi's ordering.

    Feeding the *images* of one site back in must give the same multiplicity —
    every member of an orbit has a conjugate stabiliser, hence the same order.
    """
    sg = get_spacegroup("R -3 m:H")
    orbit = site_orbit(sg, np.array(B11_SHAPE))
    for image in orbit.images:
        assert site_orbit(sg, image).multiplicity == orbit.multiplicity


@pytest.mark.parametrize("sample", [
    pytest.param(True, id="sample"),
    pytest.param(False, id="all-564", marks=pytest.mark.slow)])
def test_the_invariant_holds_across_every_setting_gemmi_knows(sample) -> None:
    """|G| / |stabiliser| over all 564 settings, at and across the tolerance.

    Positions chosen to sit on, near and off the special positions that broke
    the greedy version: the cubic ¼¼¼ and ⅛⅛⅛ sites, where a jitter admits
    some members of the site symmetry and misses others.  The fast tier takes
    every setting of the trap-chosen groups, 74 of the 564; the nightly takes
    all of them (``tests/space_group_sample.py``, WP-1547).
    """
    rng = np.random.default_rng(0)
    bases = [np.array(p) for p in ((0.1234, 0.5678, 0.9137), (0.0, 0.0, 0.0),
                                   (0.25, 0.25, 0.25), (0.5, 0.0, 0.25),
                                   (1 / 3, 2 / 3, 0.1), (0.125, 0.125, 0.125))]
    settings = [sg for sg in gemmi.spacegroup_table()
                if not sample or sg.number in TRAP_SAMPLE]
    assert len(settings) == (74 if sample else 564)
    checked = 0
    for sg in settings:
        order = len(sg.operations())
        for base in bases:
            for scale in (0.0, 3e-5, 9.9e-5, 1.01e-4, 5e-4):
                orbit = site_orbit(sg, base + scale * rng.standard_normal(3))
                assert order % orbit.multiplicity == 0
                assert orbit.multiplicity * len(orbit.stabilizer) == order
                assert orbit.shift <= SITE_TOL * (1 + 1e-9)
                checked += 1
    assert checked == 30 * len(settings)


def test_the_trap_sample_holds_every_lattice_class_the_groups_hold() -> None:
    """The sample's docstring claims all sixteen (crystal system, centring)
    pairs of the 230 groups; a member dropped later must not lose one."""
    def lattice_class(number):
        sg = gemmi.find_spacegroup_by_number(number)
        return sg.crystal_system_str(), sg.hm[0]

    every = {lattice_class(n) for n in range(1, 231)}
    assert len(every) == 16
    assert {lattice_class(n) for n in TRAP_SAMPLE} == every


def test_the_guard_message_names_the_invariant() -> None:
    """``ORBIT_NOT_A_MULTIPLICITY`` is unreachable, so it is provoked by hand."""
    from rietx.crystallography import symmetry

    sg = get_spacegroup("R -3 m:H")
    # a stabiliser that is not the snapped point's own: the only way the count
    # and |G|/|stabiliser| can disagree
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(symmetry, "_COINCIDENCE_TOL", 0.4)   # merges distinct images
        with pytest.raises(ValueError, match="ORBIT_NOT_A_MULTIPLICITY"):
            symmetry.site_orbit(sg, np.array([0.1234, 0.5678, 0.9137]))


# --- the multiplicity reaches the model, the constraints and QPA -------------


def test_one_authority_serves_the_forward_model_and_the_constraints() -> None:
    """``select_orbit_ops`` and ``stabilizer_rotations`` read the same orbit."""
    from rietx.crystallography.structure_factor import select_orbit_ops
    from rietx.crystallography.wyckoff import stabilizer_rotations

    sg = get_spacegroup("R -3 m:H")
    orbit = site_orbit(sg, np.array(B11_SHAPE))
    rot, tran = select_orbit_ops(sg, np.array(B11_SHAPE))
    assert len(rot) == len(tran) == orbit.multiplicity == 18
    assert np.array_equal(rot, orbit.rot)
    assert len(stabilizer_rotations(sg, np.array(B11_SHAPE))) == 2
    # the two answer the same question: |G| = multiplicity × |stabiliser|
    assert len(rot) * len(stabilizer_rotations(sg, np.array(B11_SHAPE))) == 36


def test_wyckoff_multiplicity_follows() -> None:
    sc = site_constraints("R -3 m:H", B11_SHAPE)
    assert sc.multiplicity == 18
    assert sc.wyckoff.startswith("18")


# --- SITE_SNAPPED_TO_SPECIAL_POSITION ----------------------------------------


def test_snap_is_reported_with_site_shift_and_multiplicity() -> None:
    sg = get_spacegroup("R -3 m:H")
    found = snap_diagnostics(sg, [("B11", B11_SHAPE)],
                             source="phase 'boron'", prefix="phases.0")
    assert len(found) == 1
    d = found[0]
    assert d.code == "SITE_SNAPPED_TO_SPECIAL_POSITION"
    assert d.level == "warning"
    assert d.where == ["phases.0.atoms.B11"]
    assert "B11" in d.message
    assert "5.0e-05" in d.message          # the shift
    assert "multiplicity 18" in d.message  # what it bought


def test_a_long_snap_list_is_cut_in_the_message_and_whole_in_where() -> None:
    """``_SNAP_MESSAGE_SITES``: the message names the first four sites and counts
    the rest, ``where`` carries every one, and the largest shift is taken over
    all of them, the unnamed fifth included."""
    sg = get_spacegroup("P m -3 m")
    offs = [1e-5, 2e-5, 1e-5, 2e-5, 4e-5]
    sites = [(f"X{k}", (0.1 + 0.05 * k, 0.5 + off, 0.5))
             for k, off in enumerate(offs)]
    [four] = snap_diagnostics(sg, sites[:4], source="phase 'p'", prefix="phases.0")
    assert "more" not in four.message and "X3" in four.message

    [d] = snap_diagnostics(sg, sites, source="phase 'p'", prefix="phases.0")
    assert d.where == [f"phases.0.atoms.X{k}" for k in range(5)]
    assert d.message.startswith("5 site(s)")
    assert "X3" in d.message and "X4" not in d.message and ", and 1 more" in d.message
    assert "The largest shift is 4.00e-05" in d.message


def test_a_structure_already_on_its_positions_says_nothing() -> None:
    sg = get_spacegroup("R -3 m:H")
    assert snap_diagnostics(sg, [("B", (R3M_X, 2 * R3M_X, R3M_Z))],
                            source="x", prefix="phases.0") == []


def test_the_cif_reader_reports_on_its_own_channel() -> None:
    """The reader's channel, the same message — bundled standards stay silent."""
    from rietx.crystallography.cif import structure_from_cif

    for path in ("tests/data/cod_1000055.cif", "tests/data/cod_1000236.cif"):
        found: list = []
        structure_from_cif(path, diagnostics=found)
        assert [d for d in found
                if d.code == "SITE_SNAPPED_TO_SPECIAL_POSITION"] == []


# --- SPACE_GROUP_SETTING_ASSUMED ---------------------------------------------


def _spinel(symbol: str) -> Structure:
    """Origin-choice-2 coordinates, which is how papers print spinel."""
    return Structure(phases=[Phase(
        name="spinel", space_group=symbol,
        cell=Cell(a=P(value=8.0806), b=P(value=8.0806), c=P(value=8.0806),
                  alpha=P(value=90.0), beta=P(value=90.0), gamma=P(value=90.0)),
        atoms=[
            Atom(label="Mg", species="Mg",
                 x=P(value=0.125), y=P(value=0.125), z=P(value=0.125)),
            Atom(label="Al", species="Al",
                 x=P(value=0.5), y=P(value=0.5), z=P(value=0.5)),
            Atom(label="O", species="O",
                 x=P(value=0.2624), y=P(value=0.2624), z=P(value=0.2624)),
        ])])


def test_the_spinel_multiplicities_swap_between_settings() -> None:
    """The measured table from issue #217, which is why the choice must be said."""
    sites = [(0.125, 0.125, 0.125), (0.5, 0.5, 0.5), (0.2624, 0.2624, 0.2624)]
    counts = {s: [len(expand_positions(get_spacegroup(s), np.array(p)))
                  for p in sites]
              for s in ("F d -3 m:1", "F d -3 m:2")}
    assert counts["F d -3 m:1"] == [16, 8, 32]
    assert counts["F d -3 m:2"] == [8, 16, 32]


@pytest.mark.parametrize("symbol,taken,others", [
    ("F d -3 m", "F d -3 m:1", ("F d -3 m:2",)),
    ("227", "F d -3 m:1", ("F d -3 m:2",)),          # a number names no setting
    ("R -3 m", "R -3 m:H", ("R -3 m:R",)),           # axes, not origin
])
def test_a_bare_ambiguous_symbol_names_what_it_took(symbol, taken, others) -> None:
    assert setting_alternatives(symbol) == (taken, others)


@pytest.mark.parametrize("symbol", ["F d -3 m:1", "F d -3 m:2", "P b c a",
                                    "R -3 m:H", "P m -3 m"])
def test_a_symbol_that_names_its_setting_is_silent(symbol: str) -> None:
    assert setting_alternatives(symbol) == ("", ())


def test_the_ambiguous_set_is_read_off_the_tables() -> None:
    from rietx.crystallography.symmetry import _settings_by_hm

    assert len(_settings_by_hm()) == 40
    assert all(len(v) > 1 for v in _settings_by_hm().values())


def test_the_setting_diagnostic_quotes_the_composition_each_implies() -> None:
    """The discriminator is the composition, not the symbol (issue #217)."""
    found = [d for d in _symmetry_silence_diagnostics(_spinel("F d -3 m"))
             if d.code == "SPACE_GROUP_SETTING_ASSUMED"]
    assert len(found) == 1
    d = found[0]
    assert d.level == "warning"
    assert d.where == ["phases.0.space_group"]
    assert "F d -3 m:1 → Al8 Mg16 O32" in d.message    # the inverted spinel
    assert "F d -3 m:2 → Al16 Mg8 O32" in d.message    # the one that was meant


def test_naming_the_setting_silences_it() -> None:
    assert [d for d in _symmetry_silence_diagnostics(_spinel("F d -3 m:2"))
            if d.code == "SPACE_GROUP_SETTING_ASSUMED"] == []


def _calcite(symbol: str) -> Structure:
    """Hexagonal-axes cell and coordinates, which is how calcite is printed."""
    return Structure(phases=[Phase(
        name="calcite", space_group=symbol,
        cell=Cell(a=P(value=4.9896), b=P(value=4.9896), c=P(value=17.061),
                  alpha=P(value=90.0), beta=P(value=90.0), gamma=P(value=120.0)),
        atoms=[
            Atom(label="Ca", species="Ca",
                 x=P(value=0.0), y=P(value=0.0), z=P(value=0.0)),
            Atom(label="C", species="C",
                 x=P(value=0.0), y=P(value=0.0), z=P(value=0.25)),
            Atom(label="O", species="O",
                 x=P(value=0.2578), y=P(value=0.0), z=P(value=0.25)),
        ])])


def test_rhombohedral_alternatives_are_named_but_never_costed() -> None:
    """`:H` against `:R` changes the *axes*, so no composition compares them.

    An origin choice keeps the axes, so one coordinate list means something
    under each setting and quoting both compositions is the whole point. Under
    `R -3 c` it is arithmetic: calcite's hexagonal Ca6 C6 O18 reads as
    Ca2 C12 O12 through rhombohedral-axis operators, and offering that as "the
    composition the other setting implies" invites the reader to recognise a
    compound that does not exist.
    """
    found = [d for d in _symmetry_silence_diagnostics(_calcite("R -3 c"))
             if d.code == "SPACE_GROUP_SETTING_ASSUMED"]
    assert len(found) == 1
    message = found[0].message
    assert "R -3 c:H" in message and "R -3 c:R" in message
    assert "→" not in message                    # no formula either way
    assert "C12" not in message and "Ca2" not in message
    assert "axes" in message

    # and the origin-choice path still costs both, which is the case that works
    spinel = [d for d in _symmetry_silence_diagnostics(_spinel("F d -3 m"))
              if d.code == "SPACE_GROUP_SETTING_ASSUMED"]
    assert "→" in spinel[0].message


def test_a_scaffold_is_not_asked_for_a_composition() -> None:
    """Outside rietveld the atoms are a placeholder, so the composition is a
    fiction — but ``:H`` against ``:R`` changes the operators, so the setting
    is still reported."""
    from rietx.schemas.structure import lebail_scaffold

    scaffold = lebail_scaffold("F d -3 m", [8.08, 8.08, 8.08, 90.0, 90.0, 90.0])
    found = _symmetry_silence_diagnostics(scaffold, "lebail")
    assert [d.code for d in found] == ["SPACE_GROUP_SETTING_ASSUMED"]
    assert "→" not in found[0].message          # no dummy-carbon formula
    assert "F d -3 m:2" in found[0].message
    # and the snap is not reported about a dummy atom
    assert [d for d in _symmetry_silence_diagnostics(scaffold, "pawley")
            if d.code == "SITE_SNAPPED_TO_SPECIAL_POSITION"] == []


# --- a setting read from stated operators ------------------------------------


def _hausmannite(symbol: str) -> Structure:
    """Mn3O4 as ``tests/data/gsas2_mn3o4_setting.gpx`` states it.

    Both cation sites are Mn, so the two settings imply the *same* cell
    contents and the composition — the discriminator everywhere else — says
    nothing here.
    """
    return Structure(phases=[Phase(
        name="Mn3O4", space_group=symbol,
        cell=Cell(a=P(value=5.76345), b=P(value=5.76345), c=P(value=9.4522),
                  alpha=P(value=90.0), beta=P(value=90.0), gamma=P(value=90.0)),
        atoms=[
            Atom(label="Mn1", species="Mn",
                 x=P(value=0.0), y=P(value=0.75), z=P(value=0.125)),
            Atom(label="Mn2", species="Mn",
                 x=P(value=0.0), y=P(value=0.0), z=P(value=0.5)),
            Atom(label="O1", species="O",
                 x=P(value=0.0), y=P(value=0.02775), z=P(value=0.25924)),
        ])])


def test_operators_pick_the_setting_they_describe() -> None:
    from rietx.crystallography.symmetry import operator_keys, setting_from_operators

    for setting in ("F d -3 m:1", "F d -3 m:2"):
        stated = operator_keys(get_spacegroup(setting))
        assert setting_from_operators("F d -3 m", stated) == setting


def test_a_symbol_with_one_setting_has_nothing_to_settle() -> None:
    from rietx.crystallography.symmetry import operator_keys, setting_from_operators

    stated = operator_keys(get_spacegroup("P n m a"))
    assert setting_from_operators("P n m a", stated) is None


def test_operators_matching_no_setting_settle_nothing() -> None:
    """A subgroup is not a setting, and a confident pin would be worse than
    the assumption it replaced."""
    from rietx.crystallography.symmetry import operator_keys, setting_from_operators

    half = frozenset(list(operator_keys(get_spacegroup("F d -3 m:2")))[:8])
    assert setting_from_operators("F d -3 m", half) is None


def test_a_translation_is_compared_in_twelfths_not_by_tolerance() -> None:
    """``-1/4`` and ``3/4`` are one translation; ``1/4`` and ``1/3`` are not."""
    from rietx.crystallography.symmetry import operator_key

    eye = np.eye(3)
    assert operator_key(eye, [-0.25, 0.0, 0.0]) == operator_key(eye, [0.75, 0, 0])
    assert operator_key(eye, [1.0, 2.0, -3.0]) == operator_key(eye, [0, 0, 0])
    assert operator_key(eye, [0.25, 0, 0]) != operator_key(eye, [1 / 3, 0, 0])


def test_the_message_drops_the_composition_where_it_separates_nothing() -> None:
    """Hausmannite is Mn12 O16 under both settings.

    Quoting one formula twice reads as evidence that the choice does not
    matter.  It does: the two Mn sites exchange multiplicities, so the message
    falls back to those and the suggestion stops claiming a ZMV that has not
    moved (WP-1118).
    """
    found = [d for d in _symmetry_silence_diagnostics(_hausmannite("I 41/a m d"))
             if d.code == "SPACE_GROUP_SETTING_ASSUMED"]
    assert len(found) == 1
    message, suggestion = found[0].message, found[0].suggestion
    assert "same cell contents (Mn12 O16)" in message
    assert "I 41/a m d:1 → 8, 4, 16" in message
    assert "I 41/a m d:2 → 4, 8, 16" in message
    assert "changes ZMV and every weight fraction" not in message + suggestion
    assert "exchange multiplicities" in message

    # and the case where the composition *does* separate them still leads with it
    spinel = [d for d in _symmetry_silence_diagnostics(_spinel("F d -3 m"))
              if d.code == "SPACE_GROUP_SETTING_ASSUMED"]
    assert "Cell contents each setting implies" in spinel[0].message
    assert "F d -3 m:2" in spinel[0].suggestion


def test_a_reader_and_a_fit_report_the_same_fact_from_one_builder() -> None:
    """``setting_diagnostics`` is the one authority; ``source`` is all that
    differs between a phase in a fit and a phase in a file."""
    from rietx.crystallography.symmetry import setting_diagnostics

    phase = _spinel("F d -3 m").phases[0]
    cell = tuple(getattr(phase.cell, n).value
                 for n in ("a", "b", "c", "alpha", "beta", "gamma"))
    sites = [(a.species, a.x.value, a.y.value, a.z.value, a.occ.value)
             for a in phase.atoms]
    (built,) = setting_diagnostics("F d -3 m", source="phase 'spinel'",
                                   where=["phases.0.space_group"],
                                   cell=cell, sites=sites)
    (at_fit,) = [d for d in _symmetry_silence_diagnostics(_spinel("F d -3 m"))
                 if d.code == "SPACE_GROUP_SETTING_ASSUMED"]
    assert built.message == at_fit.message
    assert built.suggestion == at_fit.suggestion
    assert built.where == at_fit.where


@pytest.mark.parametrize("bad", [math.nan, math.inf])
@pytest.mark.parametrize("space_group", ["P 1", "P 4"])
def test_a_position_that_is_not_finite_is_refused_by_every_reader_of_a_site(
        space_group, bad):
    """#2603: a NaN image matches nothing, itself included, so the walk over
    the images never ended (since WP-2349), and ``site_stabilizer_indices``
    answered that no operation, not even the identity, fixes the site."""

    sg = as_group(space_group)
    at = np.array([0.1, bad, 0.0])
    cell = (5.0, 5.0, 6.0, 90.0, 90.0, 90.0)
    for read in (lambda: site_orbit(sg, at), lambda: expand_orbit(sg, at),
                 lambda: expand_positions(sg, at), lambda: site_stabilizer_indices(sg, at),
                 lambda: site_twin_merge(sg, cell, at),
                 lambda: site_constraints(space_group, at)):
        with pytest.raises(ValueError, match=r"xyz \(0\.1, (nan|inf), 0\.0\) is not finite"):
            read()


@pytest.mark.parametrize("tol", [math.nan, -1e-4])
def test_a_tolerance_that_is_none_is_refused(tol):
    """The same endless walk, reached through a ``tol`` no operation passes."""
    with pytest.raises(ValueError, match="tol .* must be 0 or more"):
        site_orbit(as_group("P 4"), np.array([0.1, 0.2, 0.3]), tol=tol)
