"""WP-2053 — whether the data tell a split site from one elongated atom.

The toy is ``tests/split_site_probe.py``'s (issue #1010's): Pnma, CW neutrons
at 1.5 Å, d_min 0.78 Å, O1 across the mirror at y = 1/4.  Noise-free data, so
the true description fits to χ² ≈ 0 and the other one's refit χ² is the
separation itself, which the test predicts without refitting.
"""
from pathlib import Path

import numpy as np
import pytest

import rietx as rx
from tests.split_site_probe import (
    B_AXIS,
    O1,
    U0,
    chi2,
    fit,
    pattern,
    single_toy,
    split_toy,
)


@pytest.fixture(scope="module")
def split_arm():
    """The truth a pair 0.3 Å apart; M1 holds it, M0a refits the alternative."""
    data = pattern(split_toy(0.3), None)
    ref1, res1 = fit(split_toy(0.3), data)
    _, res0 = fit(single_toy(0.3), data)
    return data, ref1, res1, chi2(res0) - chi2(res1)


@pytest.fixture(scope="module")
def single_arm():
    """The truth one atom elongated by 0.3²/4 along b; M0a holds it."""
    data = pattern(single_toy(0.3), None)
    ref0, res0 = fit(single_toy(0.3), data)
    _, res1 = fit(split_toy(0.3), data)
    return data, ref0, res0, chi2(res1) - chi2(res0)


def test_a_split_pair_predicts_its_refit(split_arm):
    """Positive arm: the linearised step reads the refit Δχ².

    Measured 23.3 against the refit's 24.4 (4.7 %): the gap is the step's
    linearisation, not solver noise, since both fits reach χ² ≈ 0.
    """
    data, ref, res, refit = split_arm
    [row] = ref.split_site_tests(data)
    assert (row.label, row.form, row.atom) == ("O1", "split", O1)
    assert row.separation == pytest.approx(0.3, abs=1e-3)
    assert row.bound == pytest.approx(row.separation, rel=1e-6)
    assert row.d_min == pytest.approx(1.5 / (2 * np.sin(np.radians(149.95 / 2))))
    assert refit > 20.0
    assert row.delta_chi2 == pytest.approx(refit, rel=0.15)
    assert row.lambda_ == pytest.approx(
        row.delta_chi2 / (row.chi2_red * (row.esd_inflation or 1.0) ** 2))

    out = Path(__file__).parent / "output"
    out.mkdir(exist_ok=True)
    from rietx.viz.plots import plot_result
    plot_result(res, path=str(out / "split_site_tests_split_arm.png"),
                two_theta_limits=(110.0, 150.0))


def test_the_alternative_is_the_moment_matched_atom(split_arm):
    """One atom on the mirror carrying the pair's content and second moment."""
    data, ref, _, _ = split_arm
    [row] = ref.split_site_tests(data)
    pair = ref.structure.phases[0].atoms[O1]
    one = row.alternative.atoms[O1]
    assert one.y.value == pytest.approx(0.25, abs=1e-12)
    assert one.occ.value == pytest.approx(2 * pair.occ.value)
    u = one.aniso.values()
    u_half = pair.biso.value / (8 * np.pi ** 2)
    assert u[1] - u_half == pytest.approx(row.separation ** 2 / 4, rel=1e-9)
    assert u[0] == pytest.approx(u_half) and u[2] == pytest.approx(u_half)
    # the refinement itself is untouched
    assert ref.structure.phases[0].atoms[O1].aniso is None


def test_an_elongated_atom_predicts_its_refit(single_arm):
    """Negative arm: one atom held, the split pair is the alternative.

    Measured 14.5 against the refit's 14.1 (2.5 %).  Positive favours the
    description the model holds, so both arms read positive here.
    """
    data, ref, _, refit = single_arm
    [row] = ref.split_site_tests(data)
    assert row.form == "single"
    assert row.bound == pytest.approx(0.3, abs=1e-3)
    assert row.separation == row.bound
    assert refit > 10.0
    assert row.delta_chi2 == pytest.approx(refit, rel=0.15)
    half = row.alternative.atoms[O1]
    assert half.aniso is None
    assert half.occ.value == pytest.approx(0.5)
    assert 2 * (half.y.value - 0.25) * B_AXIS == pytest.approx(row.bound)
    assert half.biso.value == pytest.approx(U0 * 8 * np.pi ** 2, rel=1e-3)


@pytest.mark.parametrize("d", [0.0, 0.10])
def test_a_close_pair_reads_indistinguishable(d):
    """At d = 0 and 0.1 Å the refit moves χ² by under 0.01, and so does the step.

    d = 0 is the pair a fit drove onto its mirror (#1088): the test reads the
    fit's own orbit split, where a fresh compile would halve O1's content and
    report a Δχ² in the hundreds of thousands.
    """
    data = pattern(split_toy(d), None)
    ref, _ = fit(split_toy(max(d, 0.02)), data)
    [row] = ref.split_site_tests(data)
    assert row.form == "split"
    assert row.separation == pytest.approx(d, abs=2e-3)
    assert abs(row.delta_chi2) < 0.05


def test_sites_that_do_not_qualify_stay_silent(split_arm, single_arm):
    """La and Mn sit isotropic on special positions and O2 is a full general
    atom: no row, by default or by name, and a name says why it got none."""
    for data, ref, _, _ in (split_arm, single_arm):
        assert [r.label for r in ref.split_site_tests(data)] == ["O1"]
    data, ref, _, _ = split_arm
    with pytest.warns(UserWarning, match="'O2' matches no atom held as a split pair"):
        assert ref.split_site_tests(data, sites=["O2"]) == []
    with pytest.warns(UserWarning, match="'Zz'"):
        assert ref.split_site_tests(data, sites=["O*", "Zz"])[0].label == "O1"


def test_an_unfitted_or_structure_free_refinement_is_refused():
    """The likeliest misuse: asking before a fit, or of a Le Bail fit."""
    data = pattern(split_toy(0.3), None)
    ref = rx.Refinement(rx.Structure(phases=[split_toy(0.3)]), rx.Instrument.
                        constant_wavelength_neutron(1.5, fwhm_deg=0.3), history=False)
    with pytest.raises(ValueError, match="call fit"):
        ref.split_site_tests(data)
    ref.fit(data, mode="lebail", plan=rx.RefinementPlan(
        stages=[rx.Stage("bkg", ["instrument.background.*"])]), telemetry=False)
    with pytest.raises(ValueError, match="mode='rietveld'"):
        ref.split_site_tests(data)


def _phase(sg, cell, o1):
    P = rx.Parameter
    x, y, z, occ, aniso = o1
    return rx.Phase(
        name="t", space_group=sg, scale=P(value=0.01),
        cell=rx.Cell(**{k: P(value=v) for k, v in
                        zip(("a", "b", "c", "alpha", "beta", "gamma"), cell)}),
        atoms=[rx.Atom(label="Ba", species="Ba", x=P(value=0.2), y=P(value=0.0),
                       z=P(value=0.3), biso=P(value=0.5)),
               rx.Atom(label="O1", species="O", x=P(value=x), y=P(value=y),
                       z=P(value=z), occ=P(value=occ), biso=P(value=0.8),
                       aniso=aniso)])


HEX, MONO = (5.0, 5.0, 6.0, 90, 90, 120), (5.5, 6.0, 7.0, 90, 105, 90)


def _triangle(d):
    """Three thirds of O about the 3-fold axis of P -3, a hexagonal cell."""
    return _phase("P -3", HEX, (d / np.sqrt(3) / 5.0, 0.0, 0.25, 1 / 3, None))


def _pair(d):
    """Two halves across the mirror of P 2/m, β = 105°."""
    return _phase("P 1 2/m 1", MONO, (0.3, 0.5 + d / 12.0, 0.2, 0.5, None))


def _elongated(d):
    """One O on that mirror, elongated along b by d²/4 over an isotropic U."""
    from rietx.crystallography.adp import isotropic_u6
    u6 = isotropic_u6(0.01, MONO)
    u6[1] += d * d / 4
    return _phase("P 1 2/m 1", MONO, (0.3, 0.5, 0.2, 1.0, rx.AnisoU.from_values(u6)))


@pytest.mark.parametrize(("build", "order"), [(_triangle, 3), (_pair, 4),
                                              (_elongated, 4)])
def test_the_two_descriptions_differ_only_past_second_order(build, order):
    """The moment match is exact to second order in any cell and cluster.

    Quadrupling d multiplies the largest pattern difference by 4ⁿ where the
    descriptions first differ at order n: 16 would be an error in the second
    moment.  A pair is centrosymmetric about its midpoint and first differs at
    fourth order (measured 240 and 205); three thirds about a 3-fold axis
    carry a third moment one harmonic atom cannot, so 64 (measured 61).  It
    covers the conversions a 90° cell cannot test (γ = 120°, β = 105°), a
    cluster of three, and the elongated-atom direction.
    """
    from rietx.crystallography.structure_factor import phase_orbit_split
    from rietx.report.split_site import _merged, _parted

    grid = np.arange(10.0, 150.0, 0.05)
    inst = rx.Instrument.constant_wavelength_neutron(1.5, fwhm_deg=0.3)

    def curve(phase):
        return np.asarray(rx.Refinement(rx.Structure(phases=[phase]), inst,
                                        history=False).predict(grid))

    gaps = []
    for d in (0.05, 0.2):
        phase = build(d)
        ops = phase_orbit_split(phase)[1]
        form, alt_atom, separation, _ = (_merged(phase, 1, ops, 0.78)
                                         or _parted(phase, 1, ops))
        assert form == ("single" if build is _elongated else "split")
        assert separation == pytest.approx(d, rel=1e-6)
        alt = phase.model_copy(deep=True)
        alt.atoms[1] = alt_atom
        y0 = curve(phase)
        gaps.append(np.max(np.abs(curve(alt) - y0)) / np.max(y0))
    assert gaps[1] / gaps[0] > 0.6 * 4.0 ** order


def test_images_holding_more_than_one_atom_are_not_a_split_site():
    """Two full atoms 0.3 Å apart across the P 2/m mirror are a contact (a
    peroxide O-O), and one atom of occupancy 2 is no description of them."""
    from rietx.crystallography.structure_factor import phase_orbit_split
    from rietx.report.split_site import _merged

    pair = _pair(0.3)
    ops = phase_orbit_split(pair)[1]
    assert _merged(pair, 1, ops, 0.78)[0] == "split"
    full = pair.model_copy(deep=True)
    full.atoms[1].occ.value = 1.0
    assert _merged(full, 1, ops, 0.78) is None


@pytest.mark.parametrize("occ, split", [(0.17, True), (0.18, False)])
def test_six_images_at_a_sixth_printed_to_two_decimals_are_one_split_site(occ, split):
    """1/6 printed 0.17 sums to 1.02 over six images, and is still one atom."""
    from rietx.crystallography.structure_factor import phase_orbit_split
    from rietx.report.split_site import _merged

    phase = _phase("P 6/m", (8.0, 8.0, 5.0, 90.0, 90.0, 120.0), (0.03, 0.0, 0.0, occ, None))
    found = _merged(phase, 1, phase_orbit_split(phase)[1], 0.78)
    assert (found is not None) == split


@pytest.mark.parametrize("shape", ["prolate", "oblate"])
def test_every_anisotropic_atom_on_an_inversion_centre_gets_a_row(shape):
    """Inversion reverses every axis, so the site symmetry cannot rule out a
    disk; the row's bound is what tells a caller a split is thermal."""
    from rietx.crystallography.adp import isotropic_u6
    from rietx.crystallography.structure_factor import phase_orbit_split
    from rietx.report.split_site import _parted

    u6 = isotropic_u6(0.01, MONO)
    u6[1] += 0.01 if shape == "prolate" else -0.005
    phase = _phase("P 1 2/m 1", MONO, (0.5, 0.5, 0.5, 1.0, rx.AnisoU.from_values(u6)))
    form, half, _, bound = _parted(phase, 1, phase_orbit_split(phase)[1])
    assert form == "single"
    assert half.occ.value == pytest.approx(0.5)
    assert bound == pytest.approx(2 * np.sqrt(0.01) if shape == "prolate"
                                  else 2 * np.sqrt(0.0025), rel=1e-6)


def test_a_structure_edited_since_the_fit_is_refused(split_arm, monkeypatch):
    """A fresh orbit split would halve a pair the fit collapsed (#1088)."""
    data, ref, _, _ = split_arm
    edited = ref.structure.model_copy(deep=True)
    edited.phases[0].atoms.append(
        edited.phases[0].atoms[0].model_copy(update={"label": "La2"}))
    monkeypatch.setattr(ref, "structure", edited)
    with pytest.raises(ValueError, match="changed since the fit"):
        ref.split_site_tests(data)
