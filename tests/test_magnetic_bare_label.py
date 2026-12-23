"""A bare element label on a moment is refused (the magnetic-path owner's ruling of 2026-12-20, reversing #1806).

A bare label (``"Fe"``) states no charge, and a moment refined under a magnetic form factor depends on which
oxidation state that is.  Until 2026-12-20 the magnetic path read it as the element's most common oxidation state in
one ICSD census and warned (``MAGNETIC_ION_ASSUMED``, retired); now no ion is assumed and the label is refused,
naming the ions the table carries with their census shares (Ding, Kumagai, Oba & Burton 2020, *J. Phys. Chem. Lett.*
11, 8264, SI Table 1; ``form_factor.bare_label_error``), so the caller decides.  On an X-ray pattern a moment site's
bare *species* still takes the neutral atom's scattering factor, recorded as the ``info`` row
``MAGNETIC_SITE_CHARGE_NOT_STATED``, read for moment sites only.  These tests pin

* the refusal of ``Moment(ion="Fe")`` when the phase is built, for every element, naming the ions to state;
* that a stated ion or the stated neutral atom builds, and the two give different patterns;
* the X-ray ``info`` row: on a moment site with a bare species only, never on neutron data or a charged species.

The CIF reader's, the TOPAS reader's and ``solve_magnetic``'s refusals are in ``tests/test_magcif.py``,
``tests/test_projects_topas.py`` and ``tests/test_magnetic_solve.py``.
"""
from __future__ import annotations

import numpy as np
import pytest
from pydantic import ValidationError

import rietx as rx
from rietx.crystallography.magnetic import form_factor as ff
from rietx.refine import _charge_not_stated_diagnostics
from tests.test_magnetic_form_factor_range import FEF2_CELL, _atom, _pattern, _rutile


@pytest.mark.parametrize("element, offered", [
    ("Fe", "'Fe2+' (42%)"), ("Mn", "'Mn3+' (22%)"), ("Ti", "'Ti3+'"), ("Nb", "'Nb4+'"), ("Eu", "'Eu2+'"),
    ("U", "'U4+'"),
])
def test_a_bare_moment_ion_is_refused_when_the_phase_is_built(element, offered):
    """Positive control: ``Moment(ion="Fe")`` on FeF₂ is refused before any work, whatever the census's commonest
    ion is (Fe³⁺, which carries a moment, as much as Ti⁴⁺, which does not), and the message lists the ions to state
    with their shares.  Nothing is assumed, so no fit can run on a picked ion."""
    with pytest.raises(ValidationError) as err:
        _rutile(element, element, FEF2_CELL)
    text = str(err.value)
    assert f"'{element}' states no oxidation state" in text and "No ion is assumed" in text, text
    assert offered in text, text


def test_a_stated_ion_or_the_stated_neutral_atom_builds_and_they_differ():
    """Negative control: the same site with its ion stated, or the neutral atom stated as ``Fe0``, builds; the two
    compile to visibly different patterns, which is why the choice is the caller's."""
    for ion in ("Fe2+", "Fe3+", "Fe0"):
        assert _rutile("Fe", ion, FEF2_CELL).atoms[0].moment.ion == ion
    fe2 = np.asarray(_pattern(_rutile("Fe", "Fe2+", FEF2_CELL), 1.2).intensity)
    fe3 = np.asarray(_pattern(_rutile("Fe", "Fe3+", FEF2_CELL), 1.2).intensity)
    fe0 = np.asarray(_pattern(_rutile("Fe", "Fe0", FEF2_CELL), 1.2).intensity)
    assert np.max(np.abs(fe2 - fe3)) > 1e-4 * np.max(fe3)
    assert np.max(np.abs(fe3 - fe0)) > 1e-3 * np.max(fe3)


def _xray():
    return rx.Instrument.bragg_brentano(radiation="CuKa")


def test_the_xray_info_row_fires_on_a_moment_site_with_a_bare_species_only():
    """On an X-ray histogram a moment site's bare species keeps the neutral X-ray scattering factor and the
    fit records it as ``info``; a charged species, a site with no moment, and a neutron histogram are silent.  Read
    for moment sites only, so a bare ``F`` on the same phase never fires (WP-2037, "Attention is a cost", clause 1)."""
    bare = rx.Structure(phases=[_rutile("Fe", "Fe3+", FEF2_CELL)])
    (hit,) = _charge_not_stated_diagnostics(bare, _xray())
    assert hit.code == "MAGNETIC_SITE_CHARGE_NOT_STATED" and hit.level == "info"
    assert hit.where == ["phases.0.atoms.0.species"]
    assert "'Fe' (Fe)" in hit.message and "neutral atom" in hit.message
    assert _charge_not_stated_diagnostics(bare, rx.Instrument.constant_wavelength_neutron(2.4)) == []
    charged = bare.model_copy(update={"phases": [bare.phases[0].model_copy(update={"atoms": [
        bare.phases[0].atoms[0].model_copy(update={"species": "Fe3+"}), bare.phases[0].atoms[1]]})]})
    assert _charge_not_stated_diagnostics(charged, _xray()) == []
    no_moment = rx.Structure(phases=[bare.phases[0].model_copy(update={
        "atoms": [_atom("Fe", "Fe", (0.0, 0.0, 0.0)), _atom("F", "F", (0.3050, 0.3050, 0.0))],
        "magnetic_symmetry": None})])
    assert _charge_not_stated_diagnostics(no_moment, _xray()) == []


def test_every_census_count_is_the_sources_and_every_covered_element_has_a_row():
    """The census table the refusal quotes covers exactly the elements the form-factor table carries a row of, bar
    the 5d elements the #1824 ruling did not name (Hf, Ta, Pt, Au); the Fe, Mn and U rows are pinned to the
    source's SI Table 1 numbers."""
    rows = {ff._element(k)[0] for k in set(ff._J0) | set(ff._J0_KOBAYASHI) | set(ff._TABLE_KEY)}
    assert set(ff._ICSD_REPORTS) == rows - {"Hf", "Ta", "Pt", "Au"}
    assert ff._ICSD_REPORTS["Fe"] == {1: 119, 2: 10580, 3: 14439, 4: 222, 5: 6, 6: 8}
    assert ff._ICSD_REPORTS["Mn"] == {1: 95, 2: 9504, 3: 3188, 4: 1399, 5: 53, 6: 15, 7: 89}
    assert ff._ICSD_REPORTS["U"] == {1: 1, 2: 66, 3: 325, 4: 1002, 5: 160, 6: 4382}
    assert "Ding, Kumagai, Oba & Burton (2020)" in ff.CENSUS


def test_the_census_shares_say_when_they_do_not_add_to_100_percent():
    """Yue's follow-up 3 on #2434: the shares list only ions with a moment, so for Cr they add to about 81 %, and the
    message says what the rest is.  An element whose every census report is a listed ion says nothing of the kind."""
    cr = ff.bare_label_error("Cr").args[0]
    assert "They do not add to 100%: the rest are reports of ions that carry no moment or that this table has " \
        "no row for." in cr, cr
    listed = sum(ff._ICSD_REPORTS["Cr"][ff._element(i)[1]] for i in ff._ions_of("Cr"))
    assert 0.7 < listed / sum(ff._ICSD_REPORTS["Cr"].values()) < 0.9
    # an element whose listed shares print as 100 % (Dy: 97 % and 3 %) does not say they fall short of it
    assert "do not add to 100%" not in ff.bare_label_error("Dy").args[0]
    for element in ff._ICSD_REPORTS:
        if not ff._ions_of(element):
            continue
        counts = ff._ICSD_REPORTS[element]
        left = 1 - sum(counts.get(ff._element(i)[1], 0) for i in ff._ions_of(element)) / sum(counts.values())
        assert ("do not add to 100%" in ff.bare_label_error(element).args[0]) is (left >= 0.005), element


def test_a_bare_moment_ion_on_a_phase_says_where_to_state_it():
    """Yue's follow-up 1: the refusal names ``Atom.moment.ion``, since the reader cannot tell the moment's ion from
    the atom's species; a charged ion the table lacks does not get the hint."""
    with pytest.raises(ValidationError, match=r"Set it in `Atom.moment.ion` \(not `Atom.species`\)"):
        _rutile("Fe", "Fe", FEF2_CELL)
    with pytest.raises(ValidationError) as err:
        _rutile("Fe", "Fe9+", FEF2_CELL)
    assert "Atom.moment.ion" not in str(err.value)
