"""The 5d magnetic form factors: Kobayashi, Nagao & Ito (2011), the third stored form (#1824, WP-1918 I-e).

Kobayashi, K., Nagao, T. & Ito, M. (2011). *Acta Cryst.* A67, 473-480, doi:10.1107/S010876731102633X: ⟨j₀⟩ and
⟨j₂⟩ of 44 5d atoms and ions (Hf to Au) from Cowan's program (HFR), fitted over s = 0-1.5 Å⁻¹ in four
Gaussians and a constant, eqs (8) and (9), p. 475; Tables 2-5, pp. 477-478. What is pinned here:

* **the rows as printed**: their count, a fingerprint of every digit, four rows written out from the page, the
  ⟨j₀⟩ sum rule, and each row meeting its own computed HFR tail at s = 1.5 Å⁻¹;
* **the evaluator**: inside 1.5 Å⁻¹ it is the printed form bit for bit, past it the blend onto the tail, past 6
  the refusal every row has;
* **the labels**: a bare 5d label is refused, as every bare label is (the magnetic-path owner's ruling of
  2026-12-20); an explicit label the paper prints in several configurations is served on the ground configuration
  (the ruling on #1824, 2026-12-01), named in the approximation and warned at fit time with the ⟨j₀⟩ difference;
* **the fit**: the computed-tail info row names whose fit ended.
"""
from __future__ import annotations

import hashlib
import math
import re

import numpy as np
import pytest
from pydantic import ValidationError

import rietx as rx
from rietx.crystallography.magnetic import form_factor as ff
from tests.test_magnetic_form_factor_range import FEF2_CELL, _fit, _pattern, _rutile

#: SHA-256 of every coefficient of the Kobayashi store, both orders, in the canonical form below. The 88 rows were
#: checked against the transcribed Tables 2-5 (every cell of Tables 2-7 checked against the page render) and the 12
#: unserved ⟨j₀⟩ rows likewise, every digit equal, on 2026-12-18. Re-derive it only together with a stated
#: verification of the edited rows.
_KOBAYASHI_SHA256 = "9387f3b49444765801196cbcb79ad1424f53b6793303592d07742310a919e4cd"


def _canonical() -> bytes:
    stores = (("j0", ff._J0_KOBAYASHI), ("j2", ff._J2_KOBAYASHI))
    return "\n".join(f"{name} {ion} {tuple(repr(float(x)) for x in c)}"
                     for name, table in stores for ion, c in sorted(table.items())).encode()


def _printed(c, s, *, s2_factor: bool) -> np.ndarray:
    """Eq. (8) (⟨j₀⟩) or eq. (9) (⟨j₂⟩ = s² × the same form), written out here, never through the module."""
    s2 = np.asarray(s, dtype=np.float64) ** 2
    v = (c[0] * np.exp(-c[1] * s2) + c[2] * np.exp(-c[3] * s2) + c[4] * np.exp(-c[5] * s2)
         + c[6] * np.exp(-c[7] * s2) + c[8])
    return s2 * v if s2_factor else v


# ============================================================= the rows as printed

def test_the_5d_rows_are_kobayashis_tables_as_printed():
    """44 ions in both orders, every digit fingerprinted, and four rows written out from the page: Ir⁴⁺ ⟨j₀⟩
    (Table 3) and ⟨j₂⟩ (Table 5), and the served ground rows of W (6s² 5d⁴, Table 2) and Ir⁺ (6s¹ 5d⁷, Table 3)."""
    assert len(ff._J0_KOBAYASHI) == len(ff._J2_KOBAYASHI) == 44
    assert set(ff._J0_KOBAYASHI) == set(ff._J2_KOBAYASHI) == set(ff._KOBAYASHI_ROW)
    assert hashlib.sha256(_canonical()).hexdigest() == _KOBAYASHI_SHA256
    assert ff._J0_KOBAYASHI["Ir4+"] == (0.3969, 22.050, 0.9310, 11.768, -0.7090, 3.017, 0.3857, 1.778, -0.0047)
    assert ff._J2_KOBAYASHI["Ir4+"] == (3.5964, 16.439, 3.7872, 7.873, -1.2303, 1.092, 1.1232, 1.003, -0.0068)
    assert ff._KOBAYASHI_ROW["Ir4+"] == ("6s0 5d5", 0.0045, 0.0127)
    assert ff._J0_KOBAYASHI["W"] == (0.3653, 53.965, 0.7926, 20.078, -0.8142, 3.030, 0.6581, 2.476, -0.0023)
    assert ff._KOBAYASHI_ROW["W"][0] == "6s2 5d4"
    assert ff._J0_KOBAYASHI["Ir1+"] == (0.3604, 33.570, 0.8597, 13.993, -2.1686, 2.412, 1.9518, 2.188, -0.0036)
    assert ff._KOBAYASHI_ROW["Ir1+"] == ("6s1 5d7", 0.0142, 0.0199)


def test_the_served_configuration_of_each_multi_configuration_label_is_its_ground_configuration():
    """The ground configurations of the free atoms and ions: W, Re, Os, Ir 5dⁿ 6s² and W⁺, Re⁺, Os⁺ 5dⁿ 6s (Cowan
    1981, Table 4-3, p. 119), Ir⁺ 5d⁷ 6s (NIST ASD, Ir II ⁵F₅, which Cowan's table leaves blank). Every other
    configuration the paper prints is kept, unserved, for the warning's difference."""
    ground = {"W": "6s2 5d4", "Re": "6s2 5d5", "Os": "6s2 5d6", "Ir": "6s2 5d7",
              "W1+": "6s1 5d4", "Re1+": "6s1 5d5", "Os1+": "6s1 5d6", "Ir1+": "6s1 5d7"}
    assert {k: ff._KOBAYASHI_ROW[k][0] for k in ground} == ground
    assert set(ff._KOBAYASHI_OTHER) == set(ff._KOBAYASHI_GROUND_SOURCE) == set(ground)
    assert ff._KOBAYASHI_GROUND_SOURCE["Ir1+"].startswith("NIST ASD")
    for key, others in ff._KOBAYASHI_OTHER.items():
        assert len(others) == (2 if key[-1] != "+" else 1)
        assert all(cfg != ground[key] for cfg, _, _ in others)
    assert ff._KOBAYASHI_ROW["Au1+"][0] == "6s1 5d9"  # the only Au⁺ row the paper prints


def test_every_served_5d_j0_row_sums_to_one():
    """A + B + C + D + E = ⟨j₀⟩(0) = 1. Five terms printed to four decimals; the served rows are within 5e-4 of 1
    (W, Re, Os at the edge). Catches a prefactor digit off by ≥ 0.001; it cannot see an exponent."""
    dev = {k: abs(c[0] + c[2] + c[4] + c[6] + c[8] - 1.0) for k, c in ff._J0_KOBAYASHI.items()}
    assert max(dev.values()) <= 1e-3, max(dev.items(), key=lambda kv: kv[1])


def test_each_5d_row_meets_its_computed_tail_at_the_end_of_its_fitted_range():
    """The tail is the row's own curve (Cowan HFR configuration average) computed for rietx from s = 1.5 Å⁻¹; the
    printed row ends within 10 of its fit errors e of it (the largest measured, 5.6 e, Au⁵⁺ ⟨j₂⟩). An independent
    check of each row's digits, the exponents included, near the end of its range."""
    curves = ff.computed_curves()
    far = {}
    for key, (_cfg, e0, e2) in ff._KOBAYASHI_ROW.items():
        c = curves[key]
        assert c.kind == "tail" and c.stol[0] == ff.S_MAX_KOBAYASHI == 1.5
        for order, store, e in ((0, ff._J0_KOBAYASHI, e0), (2, ff._J2_KOBAYASHI, e2)):
            jump = abs(float(_printed(store[key], 1.5, s2_factor=bool(order))) - c.values[f"j{order}"][0])
            if jump > 10 * e / 100:
                far[(key, order)] = round(jump / (e / 100), 1)
    assert far == {}


# ============================================================= the evaluator

@pytest.mark.parametrize("ion", ["Ir4+", "Re3+", "W1+", "Au1+", "Hf2+"])
def test_inside_its_range_a_5d_row_is_the_printed_form_and_past_it_the_blend(ion):
    """Inside s ≤ 1.5 Å⁻¹ ``j0``/``j2`` are eqs (8)/(9) to 1e-14; past the blend width they are the computed tail,
    and every value past 1.5 is finite and small (|⟨j₀⟩| < 0.01, |⟨j₂⟩| < 0.02)."""
    key = ff._key(ion)
    s = np.linspace(0.0, 1.5, 151)
    np.testing.assert_allclose(np.asarray(ff.j0(ion, s)), _printed(ff._J0_KOBAYASHI[key], s, s2_factor=False),
                               rtol=0, atol=1e-14)
    np.testing.assert_allclose(np.asarray(ff.j2(ion, s)), _printed(ff._J2_KOBAYASHI[key], s, s2_factor=True),
                               rtol=0, atol=1e-14)
    assert ff.fitted_range(ion) == 1.5
    far = np.array([2.0, 3.0, 6.0])
    tail = ff.computed_curves()[key]
    np.testing.assert_allclose(np.asarray(ff.j0(ion, far)), np.interp(far, tail.stol, tail.values["j0"]),
                               rtol=0, atol=1e-6)
    past = np.linspace(1.5, 6.0, 451)
    assert np.all(np.abs(np.asarray(ff.j0(ion, past))) < 0.01)
    assert np.all(np.abs(np.asarray(ff.j2(ion, past))) < 0.02)


def test_past_its_fitted_range_every_5d_row_is_small():
    """|⟨j₀⟩| ≤ 0.005 and |⟨j₂⟩| ≤ 0.016 over s = 1.5-6 Å⁻¹ on all 44 rows, so f² is under 3e-5 at g = 2 and under
    5e-4 at g = 1: the sizes the audit row of ``MAGNETIC_FORM_FACTOR_COMPUTED_TAIL`` and the manual state."""
    past = np.linspace(1.5, 6.0, 451)
    for ion in (ff._public(k) for k in ff._J0_KOBAYASHI):
        j0, j2 = np.asarray(ff.j0(ion, past)), np.asarray(ff.j2(ion, past))
        assert np.abs(j0).max() <= 0.005 and np.abs(j2).max() <= 0.016, ion
        assert (j0 ** 2).max() < 3e-5 and ((j0 + j2) ** 2).max() < 5e-4, ion


def test_a_5d_row_is_refused_past_s_6_and_by_coefficients():
    """Past s = 6 Å⁻¹ a 5d row raises as every row does. ``coefficients`` returns Brown's 7-tuples and cannot hold
    a nine-coefficient row, so it refuses by name rather than return the wrong shape."""
    with pytest.raises(ValueError, match="past s = 6"):
        ff.j0("Ir4+", 6.5)
    with pytest.raises(KeyError, match="nine coefficients"):
        ff.coefficients("Os4+")


def test_a_5d_ion_takes_g_from_the_caller_and_defaults_to_two():
    """No free-ion Hund g is assumed for a 5d ion in a crystal field (Ir⁴⁺ J_eff = ½): g defaults to 2, and a
    stated g brings in ⟨j₂⟩ by the dipole combination."""
    assert ff.assumed_lande_g("Ir4+") is None and ff.resolve_g("Ir4+", None) == 2.0
    assert ff.has_j2("Ir4+")
    s = np.linspace(0.0, 1.2, 13)
    np.testing.assert_allclose(np.asarray(ff.magnetic_form_factor("Ir4+", s, g=1.5)),
                               np.asarray(ff.j0("Ir4+", s)) + (2.0 / 1.5 - 1.0) * np.asarray(ff.j2("Ir4+", s)),
                               rtol=0, atol=1e-15)


# ============================================================= the labels

#: Every 5d element the table serves, with the ions its refusal offers: those with a moment (Au⁺ is 5d¹⁰, so its
#: excited row is not offered), then the neutral atom where the paper prints one.
OFFERED = {
    "Hf": ["Hf2+", "Hf3+"], "Ta": ["Ta2+", "Ta3+", "Ta4+"],
    "W": ["W1+", "W2+", "W3+", "W4+", "W5+", "W0"],
    "Re": ["Re1+", "Re2+", "Re3+", "Re4+", "Re5+", "Re6+", "Re0"],
    "Os": ["Os1+", "Os2+", "Os3+", "Os4+", "Os5+", "Os6+", "Os7+", "Os0"],
    "Ir": ["Ir1+", "Ir2+", "Ir3+", "Ir4+", "Ir5+", "Ir6+", "Ir0"],
    "Pt": ["Pt1+", "Pt2+", "Pt3+", "Pt4+", "Pt5+", "Pt6+"],
    "Au": ["Au2+", "Au3+", "Au4+", "Au5+"],
}


@pytest.mark.parametrize("element", sorted(OFFERED))
def test_a_bare_5d_label_is_refused_naming_the_ions_to_state(element):
    """No ion is assumed for a bare label (the magnetic-path owner's ruling of 2026-12-20): each 5d element is refused
    with the message every bare label gets, offering the ions the table serves for it. No census share is quoted: the
    ICSD census this module carries has no 5d row."""
    err = ff.bare_label_error(element)
    assert isinstance(err, ValueError)
    text = err.args[0]
    assert f"{element!r} states no oxidation state" in text and "No ion is assumed for a bare label" in text, text
    assert re.findall(r"'([A-Z][a-z]?\d[+]?)'", text) == OFFERED[element], text
    assert "%" not in text and "census" not in text, text
    for lookup in (lambda: ff.j0(element, 0.1), lambda: ff.magnetic_form_factor(element, 0.1),
                   lambda: _rutile(element, element, FEF2_CELL)):
        with pytest.raises(ValueError, match=f"'{element}' states no oxidation state"):
            lookup()
    assert not ff.has_ion(element)


def test_a_bare_5d_ion_on_a_phase_or_set_in_place_is_refused_naming_where_to_state_it():
    """The structure's own refusals treat a bare 5d ion as they do a bare ``Fe``: one built with it is told the field
    that states the ion, and one that had it set in place (which runs no validator) is refused with its site."""
    with pytest.raises(ValidationError, match=r"Set it in `Atom.moment.ion` \(not `Atom.species`\)"):
        _rutile("Ir", "Ir", FEF2_CELL)
    structure = rx.Structure(phases=[_rutile("Ir", "Ir4+", FEF2_CELL)])
    structure._refuse_unstated_moment_ions()
    structure.phases[0].atoms[0].moment.ion = "Ir"
    with pytest.raises(ValueError, match=r"phases\[0\]\.atoms\[0\] \('Ir'\): 'Ir' states no oxidation state"):
        structure._refuse_unstated_moment_ions()


@pytest.mark.parametrize("ion", ["W5+", "Re4+", "Os5+", "Ir4+", "W0", "Re1+"])
def test_an_explicit_5d_ion_builds_and_evaluates(ion):
    """The positive arm of the refusal above: the same phase with its ion stated builds."""
    phase = _rutile(ff._element(ion)[0], ion, FEF2_CELL)
    assert phase.atoms[0].moment.ion == ion and ff.has_ion(ion) and ion in ff.magnetic_ions()
    assert 0.0 < float(ff.j0(ion, 0.2)) < 1.0


#: ``(ion, other configuration): (s of the largest ⟨j₀⟩ difference on a 0.01 Å⁻¹ grid, that difference, the moment's
#: change there in %, its change at s = 0.3 Å⁻¹ in %)`` at g = 2, computed from the paper's printed Tables 2 and 3 by a script that does not
#: import rietx. A fitted moment goes as 1/⟨j₀⟩, so its change is served/other − 1, not other/served − 1.
MOMENT_CHANGE = {
    ("W0", "6s0 5d6"): (0.14, -0.071, 16, 63), ("W0", "6s1 5d5"): (0.15, -0.034, 8, 27),
    ("W1+", "6s0 5d5"): (0.16, -0.029, 7, 25),
    ("Re0", "6s0 5d7"): (0.15, -0.063, 14, 41), ("Re0", "6s1 5d6"): (0.16, -0.030, 7, 18),
    ("Re1+", "6s0 5d6"): (0.17, -0.026, 6, 18),
    ("Os0", "6s0 5d8"): (0.16, -0.056, 12, 31), ("Os0", "6s1 5d7"): (0.17, -0.027, 6, 14),
    ("Os1+", "6s0 5d7"): (0.18, -0.023, 6, 14),
    ("Ir0", "6s0 5d9"): (0.17, -0.051, 11, 25), ("Ir0", "6s1 5d8"): (0.18, -0.024, 5, 12),
    ("Ir1+", "6s0 5d8"): (0.19, -0.021, 5, 11),
}


@pytest.mark.parametrize("element", ["Hf", "Ta", "W", "Re", "Os", "Ir", "Pt", "Au"])
def test_a_bare_5d_refusal_says_what_an_unlisted_ion_is(element):
    """A bare ``Hf`` is offered Hf²⁺ and Hf³⁺ alone, and most sites are Hf⁴⁺. A 3d refusal's census sentence says the
    rest carry no moment or have no row; an element with no census says it too, and quotes no share."""
    text = ff.bare_label_error(element).args[0]
    assert "An ion not listed carries no moment or has no row in this table." in text and "census" not in text
    assert "An ion not listed" not in ff.bare_label_error("Ti").args[0]


def test_an_explicit_multi_configuration_label_names_its_configuration_and_the_moments_change():
    """``Re0``, ``W0`` and ``Ir1+`` say which configuration they are served on, its source, and for each other printed
    configuration how much the moment would change, with its sign, where ⟨j₀⟩ differs most and at s = 0.3 Å⁻¹: the
    site's own two figures and no range over the other labels. A single-configuration ion, Au⁺ and a bare label say
    nothing."""
    assert "Re0's ground configuration, 6s2 5d5 (Cowan 1981, Table 4-3)" in ff.configuration_assumed("Re0")
    assert "6s1 5d7 (NIST ASD, Ir II ground level 5F5)" in ff.configuration_assumed("Ir1+")
    said = {}
    for key in ff._KOBAYASHI_OTHER:
        ion = ff._public(key)
        for cfg, m_at, stol_at, m_end in re.findall(
                r"(6s\d 5d\d) \(moment ([+-]\d+) % at s = ([\d.]+) Å⁻¹, ([+-]\d+) % at s = 0\.3 Å⁻¹\)",
                ff.configuration_assumed(ion)):
            said[ion, cfg] = (float(stol_at), int(m_at), int(m_end))
    assert said == {pair: (stol, at, end) for pair, (stol, _gap, at, end) in MOMENT_CHANGE.items()}
    # the ends of the ranges the help entry, the audit row and the manual state
    gaps, at, end = ([row[i] for row in MOMENT_CHANGE.values()] for i in (1, 2, 3))
    assert (max(gaps), min(gaps), min(at), max(at), min(end), max(end)) == (-0.021, -0.071, 5, 16, 11, 63)
    # the change grows from 0 at s = 0 to s = 0.3, as the suggestion says, and ⟨j₀⟩ crosses zero at 0.34-0.39
    stol = np.arange(501) * 0.001
    crossings = []

    def curve(c):
        return sum(c[2 * i] * np.exp(-c[2 * i + 1] * stol * stol) for i in range(4)) + c[8]

    for k, others in ff._KOBAYASHI_OTHER.items():
        served = curve(ff._J0_KOBAYASHI[k])
        crossings.append(stol[int(np.argmax(served < 0))])
        for cfg, _, c in others:
            change, (stol_at, gap, _at, _end) = served / curve(c) - 1, MOMENT_CHANGE[ff._public(k), cfg]
            assert abs(change[0]) < 0.001 and np.all(np.diff(change[10:301]) > 0), k
            assert (curve(c) - served)[round(1000 * stol_at)] == pytest.approx(gap, abs=0.0005), k
    assert (round(min(crossings), 2), round(max(crossings), 2)) == (0.34, 0.39)
    for label in ("Ir", "Ir4+", "W2+", "Au1+", "Fe2+"):
        assert ff.configuration_assumed(label) is None, label


def test_the_stated_change_corrects_a_moment_read_on_the_served_row():
    """The percentage checked against what it claims: an amplitude made on the other row and read on the served one
    returns a moment too small by the stated change, for a reflection at the s it is stated at."""
    for (ion, cfg), (stol_at, _gap, m_at, m_end) in MOMENT_CHANGE.items():
        key = ff._key(ion)
        other = next(c for name, _e, c in ff._KOBAYASHI_OTHER[key] if name == cfg)
        for stol, percent in ((stol_at, m_at), (0.3, m_end)):
            truth, s2 = 2.0, np.array([stol * stol])
            amplitude = truth * ff._jn_kobayashi(other, s2, stol2_factor=False)
            fitted = float((amplitude / ff.magnetic_form_factor(ion, np.array([stol]), None))[0])
            assert truth / fitted - 1 == pytest.approx(percent / 100, abs=0.0051), (ion, cfg, stol)


def test_a_5d_ion_with_no_g_is_told_what_g_2_leaves_out_with_both_signs():
    """A 5d ion with no stated g is served at g = 2, ⟨j₀⟩ alone, and the text sizes the moment's change for that ion at
    an orbital share 2/g − 1 = L/(L + 2S) of ±0.25, smaller and larger. Every figure is computed here from the printed
    form, never through the module. A stated g, 2 included, and every ion that is not 5d say nothing."""
    def printed(c, stol):
        return sum(c[2 * i] * math.exp(-c[2 * i + 1] * stol * stol) for i in range(4)) + c[8]

    pattern = re.compile(r"for example, a share of \+0\.25 \(g = 1\.6\) the moment would be (\d+) % smaller at s = sinθ/λ = 0\.1 Å⁻¹ and "
                         r"(\d+) % smaller at 0\.2; with −0\.25 \(g = 2\.67\), (\d+) % and (\d+) % larger")
    said = {}
    for key, j0 in ff._J0_KOBAYASHI.items():
        ion = ff._public(key)
        text = ff.g_not_stated(ion, None)
        assert "states no Landé g, so the fit uses g = 2" in text, ion
        said[ion] = tuple(int(n) for n in pattern.search(text).groups())
        # an amplitude made at that share, read at g = 2, is off by the stated change: smaller, smaller, larger, larger
        true = []
        for share in (0.25, -0.25):
            for stol in (0.1, 0.2):
                a, b = printed(j0, stol), stol * stol * printed(ff._J2_KOBAYASHI[key], stol)
                true.append(100 * (a / (a + share * b) - 1))
        assert true[0] < 0 and true[1] < 0 and true[2] > 0 and true[3] > 0, ion
        assert said[ion] == tuple(round(abs(x)) for x in true), ion
    assert len(said) == 44
    assert (said["Ir4+"], said["W5+"]) == ((2, 9, 2, 11), (2, 11, 2, 14))
    # the ends of the ranges the theory page and the audit row state
    assert [(min(c), max(c)) for c in zip(*said.values())] == [(2, 4), (7, 20), (2, 4), (8, 34)]
    # the two directions hold until f crosses zero, at −0.25 or at g = 2: the 0.27 to 0.44 the help and manual state
    grid = [n / 1000 for n in range(601)]
    zeros = [next(s for s in grid if printed(j0, s) + w * s * s * printed(ff._J2_KOBAYASHI[key], s) < 0)
             for key, j0 in ff._J0_KOBAYASHI.items() for w in (-0.25, 0.0)]
    assert (round(min(zeros), 3), round(max(zeros), 3)) == (0.265, 0.438)
    # an opposing orbital moment larger than 2S gives a share above +1: 5d¹ as a free ion, L = 1.8, 2S = −0.6
    assert 2 / ff.lande_g(0.5, 2.0, 1.5) - 1 == pytest.approx(1.8 / (1.8 - 0.6)) == pytest.approx(1.5)
    for ion, g in (("Ir4+", 2.0), ("Ir4+", 1.2), ("Ir1+", 2.0), ("Fe3+", None), ("Ru3+", None), ("Dy3+", None), ("Ir", None)):
        assert ff.g_not_stated(ion, g) is None, (ion, g)


def test_the_approximation_names_kobayashi_the_configuration_and_the_tail():
    name = ff.approximation_name
    assert "Kobayashi, Nagao & Ito 2011 (6s0 5d5) to s = 1.5 Å⁻¹" in name("Ir4+", None, stol_max=1.2)
    assert "computed tail" not in name("Ir4+", None, stol_max=1.2)
    assert "computed tail beyond (Cowan RCN" in name("Ir4+", None, stol_max=1.7)
    assert "row: ground configuration (Cowan 1981, Table 4-3); also tabulated, not served: 6s0 5d7, 6s1 5d6" \
        in name("Re0", None)
    assert "row: excited configuration 6s1 5d9; the ground 5d10 1S" in name("Au1+", None)
    assert "Brown" not in name("Os4+", None)


# ============================================================= the fit

def test_a_fit_with_an_explicit_multi_configuration_5d_moment_warns_once_per_site():
    """An ``Ir1+`` moment on the rutile site fits on Ir⁺'s ground row and carries one
    ``MAGNETIC_CONFIGURATION_ASSUMED`` warning on the site's ion naming the unserved configuration; ``Ir4+``
    carries none."""
    from rietx.refine import _configuration_assumed_diagnostics

    phase = _rutile("Ir", "Ir1+", FEF2_CELL)
    _ref, result = _fit(phase, 2.4, _pattern(phase, 2.4))
    hits = [d for d in result.diagnostics if d.code == "MAGNETIC_CONFIGURATION_ASSUMED"]
    assert len(hits) == 1
    (hit,) = hits
    assert hit.level == "warning" and hit.where == ["phases.0.atoms.Ir.moment.ion"]
    assert "site 'Ir'" in hit.message and "6s0 5d8" in hit.message and "oxidation state meant" in hit.suggestion
    assert hit.explanation is not None
    # the site's own change of moment, with its sign, and no range over the other labels
    assert "moment +5 % at s = 0.19" in hit.message and "+11 % at s = 0.3" in hit.message and "g = 2" in hit.message
    assert "39 %" not in hit.message + hit.suggestion and "63 %" not in hit.message + hit.suggestion
    # s is defined, and below the first s the figure is said to be a ceiling
    assert "s = sinθ/λ = 1/2d" in hit.message and "less than the first percentage" in hit.suggestion
    neutron, xray = rx.Instrument.constant_wavelength_neutron(2.4), rx.Instrument.bragg_brentano()
    assert _configuration_assumed_diagnostics(
        rx.Structure(phases=[_rutile("Ir", "Ir4+", FEF2_CELL)]), [neutron], "rietveld") == []
    # said only where the form factor is evaluated: never for X-rays alone or without a structure model
    stated = rx.Structure(phases=[phase])
    assert len(_configuration_assumed_diagnostics(stated, [xray, neutron], "rietveld")) == 1
    assert _configuration_assumed_diagnostics(stated, [xray], "rietveld") == []
    assert _configuration_assumed_diagnostics(stated, [neutron], "lebail") == []
    own = rx.Structure(phases=[phase.model_copy(update={"intensities": "pawley"}), phase])
    assert [d.where for d in _configuration_assumed_diagnostics(own, [neutron], "rietveld")] == [
        ["phases.1.atoms.Ir.moment.ion"]]


def test_a_fit_at_an_unstated_5d_g_warns_and_says_a_different_thing_from_the_configuration():
    """``Ir1+`` with no g leaves two things open, its configuration and its g, and carries one warning for each: each
    names its own choice and its own ``where``. Stating g, 2 included, ends the second alone."""
    from rietx.refine import _g_not_stated_diagnostics

    def moment(ion, g):
        phase = _rutile("Ir", ion, FEF2_CELL)
        phase.atoms[0].moment.g = g
        return phase

    codes = ("MAGNETIC_CONFIGURATION_ASSUMED", "MAGNETIC_G_NOT_STATED")
    data = _pattern(moment("Ir1+", 2.0), 2.4)
    _ref, result = _fit(moment("Ir1+", None), 2.4, data)
    configuration, unstated = ([d for d in result.diagnostics if d.code == code] for code in codes)
    assert len(configuration) == len(unstated) == 1
    (configuration,), (unstated,) = configuration, unstated
    assert configuration.level == unstated.level == "warning"
    assert configuration.where == ["phases.0.atoms.Ir.moment.ion"] and unstated.where == ["phases.0.atoms.Ir.moment.g"]
    assert "ground configuration" in configuration.message and "Landé" not in configuration.message
    assert "site 'Ir' ('Ir1+') states no Landé g" in unstated.message and "configuration" not in unstated.message
    assert "`Moment.g`" in unstated.suggestion and "2.0 if you mean spin only" in unstated.suggestion
    assert "can differ from a measured g" in unstated.suggestion and unstated.explanation is not None
    for g in (2.0, 1.2):
        _ref, result = _fit(moment("Ir1+", g), 2.4, data)
        assert [d.code for d in result.diagnostics if d.code in codes] == ["MAGNETIC_CONFIGURATION_ASSUMED"], g
    # said only where the form factor is evaluated, once per site
    neutron, xray = rx.Instrument.constant_wavelength_neutron(2.4), rx.Instrument.bragg_brentano()
    stated = rx.Structure(phases=[moment("Ir4+", None)])
    assert len(_g_not_stated_diagnostics(stated, [xray, neutron], "rietveld")) == 1
    assert _g_not_stated_diagnostics(stated, [xray], "rietveld") == []
    assert _g_not_stated_diagnostics(stated, [neutron], "lebail") == []
    two = rx.Structure(phases=[moment("Ir4+", None).model_copy(update={"intensities": "pawley"}),
                               moment("Ir4+", None), moment("Ir4+", 2.0), moment("Fe2+", None)])
    assert [d.where for d in _g_not_stated_diagnostics(two, [neutron], "rietveld")] == [["phases.1.atoms.Ir.moment.g"]]


@pytest.mark.parametrize("route", ["fit", "run_stage", "redrawn", "joint", "series"])
def test_every_route_that_computes_a_moment_warns_of_the_configuration_once(route):
    """The ruling on #1824 has the caller warned, whichever way the row is reached: a whole fit, one stage, a history
    step drawn again after a checkout, a joint fit (once, not per pattern) and each entry of a series. The unstated g
    of the same site is said on every one of them too."""
    codes = ("MAGNETIC_CONFIGURATION_ASSUMED", "MAGNETIC_G_NOT_STATED")
    phase = _rutile("Ir", "Ir1+", FEF2_CELL)
    data = _pattern(phase, 2.4)
    instrument = rx.Instrument.constant_wavelength_neutron(2.4)
    stage = rx.Stage("all", ["phases.*.scale", "phases.*.atoms.*.moment.dof*"])
    plan = rx.RefinementPlan(stages=[stage])
    structure = rx.Structure(phases=[phase])
    if route == "joint":
        answers = [rx.JointRefinement(structure, [instrument, instrument.model_copy(deep=True)]).fit(
            [data, data], plan=plan)]
    elif route == "series":
        answers = rx.SequentialRefinement(structure, instrument).fit([data, data], plan=plan).entries
        assert len(answers) == 2
    else:
        ref = rx.Refinement(structure, instrument)
        answers = [ref.run_stage(data, stage) if route == "run_stage" else ref.fit(data, plan=plan)]
        # a single stage's node stores its diagnostics, so replaying it returns the warning; a fit's stores none
        replayed = [d.code for d in rx.replay(ref.history, ref.history.head, data).diagnostics]
        assert [replayed.count(c) for c in codes] == ([1, 1] if route == "run_stage" else [0, 0])
        if route == "redrawn":
            ref.checkout(ref.history.head)
            ref._recompute_answer(data, covariance=False)
            answers = [ref.result_]
    for answer in answers:
        assert [[d.code for d in answer.diagnostics].count(c) for c in codes] == [1, 1]


def test_a_topas_refusal_of_a_bare_5d_site_picks_no_charge_for_its_example():
    """The example charge is the first ion the refusal offers, the commonest where a census ranks them. No 5d element
    is ranked, so ``occ Ir`` is told the spelling and no charge: 1+ first would name an ion nothing points to."""
    from rietx.io.projects.topas import _charge_example

    assert _charge_example(ff.bare_label_error("Fe").args[0]) == " (occ Fe+3 for Fe3+)"
    for element in OFFERED:
        assert _charge_example(ff.bare_label_error(element).args[0]) == \
            f" (occ {element}+n for the ion of charge n+)"


def test_a_5d_fit_past_kobayashis_range_names_their_fit_in_the_tail_row():
    """Ir⁴⁺ at λ = 0.55 Å reaches s ≈ 1.7 Å⁻¹: one ``MAGNETIC_FORM_FACTOR_COMPUTED_TAIL`` naming Kobayashi, Nagao &
    Ito's fit, never Brown's, and ``past_fitted_range`` says whose fit ended."""
    (rec,) = ff.past_fitted_range("Ir4+", np.array([1.0, 1.7]), g=2.0)
    assert (rec.fitted_by, rec.s_max) == ("Kobayashi, Nagao & Ito", 1.5)
    assert ff.past_fitted_range("Fe2+", np.array([1.7]), g=2.0)[0].fitted_by == "Brown"
    phase = _rutile("Ir", "Ir4+", FEF2_CELL)
    _ref, result = _fit(phase, 0.55, _pattern(phase, 0.55))
    (hit,) = [d for d in result.diagnostics if d.code == "MAGNETIC_FORM_FACTOR_COMPUTED_TAIL"]
    assert "Ir4+ ⟨j0⟩" in hit.message and "Kobayashi, Nagao & Ito's fit ends at 1.5" in hit.message
    assert "past the range Kobayashi, Nagao & Ito fitted" in hit.message and "Brown" not in hit.message
