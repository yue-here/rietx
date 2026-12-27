"""WP-2056: ``LOW_ANGLE_ASYMMETRY_UNCALIBRATED`` — the lowest lines are magnetic.

Issue #1090's point 2.  On a constant-wavelength neutron pattern whose lowest
seen lines are all magnetic-only, no nuclear line in the sample checks the
axial asymmetry where it is largest.  The finding reports each such line's
position shift and decides nothing.

The arms, on the synthetic CrSBr k = (0, 0, 1/2) pattern of
``tests/_synthetic_crsbr.py`` (λ 2.449 Å; the magnetic (0 0 1) of the a,b,2c
child at 8.9°, the first nuclear line, (0 0 2), at 17.8°):

- **positive**: the truth is drawn with S/L = H/L = 0.03 and fitted with the
  asymmetry at 0.  The lowest line's shift is negative (the observed line
  sits low) by many esds.
- **null, same geometry**: no asymmetry in the truth or the model.  The finding
  still fires, because what fires it is the geometry, and the shift is inside
  three esds of zero.  This is the arm that fails if the shift were biased.
- **silent**: the same pattern fitted from 12°, above the magnetic line, so
  the lowest seen line is nuclear; and the paramagnetic pattern fitted with no
  magnetic component at all.
- **zero moments, Le Bail and Pawley** (Yue's review of #1493, before-merge
  item 1): the positive arm's truth fitted with every moment at 0.  The
  intensity is extracted anyway, so the magnetic (0 0 1) is still seen, and
  it must still read as magnetic-only and fire.
- **apertures refined** (the same review's item 3, finished): S/L and H/L
  freed in a second stage, and a tied pair freed on a truth with none, which
  ends on the bound at 0.

The real-data case (Ba₂FeSbSe₅ on G4.1 at 1.5 K) is asserted beside its
fixture, in ``tests/test_magnetic_series.py``.  PNGs of the lowest lines go to
``tests/output/`` (gitignored), stems ``low_angle_asymmetry_*``.
"""

from __future__ import annotations

import math
import time
from pathlib import Path

import numpy as np
import pytest

import rietx as rx
import rietx.report.magnetic as M
from rietx.report.magnetic import _line_shifts
from rietx.strategy.staged import PLAN_PRESETS
from tests import _synthetic_crsbr as G

pytestmark = pytest.mark.xdist_group("low-angle-asymmetry")

CODE = "LOW_ANGLE_ASYMMETRY_UNCALIBRATED"
SEED = 2056
ASYMMETRY = 0.03
_STARTED = time.time()  # a PNG older than this run is a stale one


def _truth(asymmetry: float) -> rx.PatternData:
    ins = G.instrument()
    ins.geometry.axial_sl.value = ins.geometry.axial_hl.value = asymmetry
    ref = rx.Refinement(rx.Structure(phases=[G.child_phase()]), ins)
    mean = np.asarray(ref.predict(G.blank()), dtype=float)
    counts = np.random.default_rng(SEED).poisson(mean).astype(float)
    return rx.PatternData(two_theta=G.TWO_THETA.tolist(), intensity=counts.tolist(),
                          sigma=np.sqrt(np.maximum(counts, 1.0)).tolist())


def _fit(data, limits=None, aperture=0.0, free_apertures=None):
    """``free_apertures``: ``"both"`` frees S/L and H/L in a second stage,
    ``"tied"`` ties H/L to S/L and frees S/L alone."""
    ins = G.instrument()
    ins.geometry.axial_sl.value = ins.geometry.axial_hl.value = aperture
    ref = rx.Refinement(G.start_structure(), ins)
    G.apply_ties(ref)
    first = PLAN_PRESETS["magnetic_width"]().stages[0]
    stages = [first]
    if free_apertures is not None:
        extra = ["instrument.geometry.axial_sl"]
        if free_apertures == "tied":
            ref.tie("instrument.geometry.axial_hl", "instrument.geometry.axial_sl")
        else:
            extra.append("instrument.geometry.axial_hl")
        stages.append(rx.Stage("asymmetry", list(first.turn_on) + extra))
    res = ref.fit(data, plan=rx.RefinementPlan(stages=stages),
                  two_theta_limits=limits)
    return ref, res


def _fit_zero_moments(data, mode):
    """Every moment at 0, fitted in ``mode`` with background, U and W free."""
    st = G.start_structure()
    for atom in st.phases[0].atoms:
        if atom.moment is not None:
            for ax in ("crystalaxis_x", "crystalaxis_y", "crystalaxis_z"):
                getattr(atom.moment, ax).value = 0.0
    ref = rx.Refinement(st, G.instrument())
    G.apply_ties(ref)
    res = ref.fit(data, mode=mode, plan=rx.RefinementPlan(stages=[rx.Stage(
        mode, ["instrument.background.c*", "instrument.profile.u",
               "instrument.profile.w"])]))
    return ref, res


def _lowest(ref):
    """The lowest seen line's (position, shift, esd), read the way the finding reads it."""
    model, values = ref._model, ref._answer["values"]
    r = np.asarray(model.y_obs) - np.asarray(model.evaluate(values))
    _, pos, _, frac, shift, esd, _ = _line_shifts(model, values, r,
                                                 np.asarray(model.sigma))[0]
    return pos, frac, shift, esd


def _draw(res, stem):
    from rietx.viz.plots import plot_result

    out = Path(__file__).parent / "output"
    out.mkdir(exist_ok=True)
    plot_result(res, path=str(out / f"low_angle_asymmetry_{stem}.png"),
                two_theta_limits=(6.0, 20.0))


@pytest.fixture(scope="module")
def arms():
    out = {"positive": _fit(_truth(ASYMMETRY)), "null": _fit(_truth(0.0))}
    out["set"] = _fit(_truth(ASYMMETRY), aperture=ASYMMETRY)
    out["above"] = _fit(_truth(ASYMMETRY), limits=(12.0, 130.0))
    out["refined"] = _fit(_truth(ASYMMETRY), aperture=0.01, free_apertures="both")
    out["refined_to_zero"] = _fit(_truth(0.0), aperture=0.01, free_apertures="tied")
    for mode in ("lebail", "pawley"):
        out[f"{mode}_zero_moments"] = _fit_zero_moments(_truth(ASYMMETRY), mode)
    nuc = rx.Refinement(rx.Structure(phases=[G.nuclear_phase()]), G.instrument())
    out["paramagnetic"] = (nuc, nuc.fit(G.pattern("paramagnetic"), plan=rx.RefinementPlan(
        stages=[rx.Stage("nuclear", ["phases.*.scale", "instrument.background.c*"])])))
    # every test refinement draws its obs/calc/diff PNG (tests/CLAUDE.md
    # § Running), not only the two arms the shift is read on
    for stem, (_, res) in out.items():
        _draw(res, stem)
    return out


def _findings(res):
    return [d for d in res.diagnostics if d.code == CODE]


def test_every_arm_draws_its_png(arms):
    """Yue's review of #1493, follow-up 8: only the positive and null arms drew
    obs/calc/diff PNGs; tests/CLAUDE.md § Running asks it of every test
    refinement.  Fails on main, which drew two of the nine."""
    out = Path(__file__).parent / "output"
    png = {stem: out / f"low_angle_asymmetry_{stem}.png" for stem in arms}
    missing = [stem for stem, p in png.items()
               if not p.is_file() or p.stat().st_mtime < _STARTED - 1.0]
    assert not missing, missing


def test_an_asymmetry_the_model_lacks_shows_as_a_negative_shift_at_the_magnetic_line(arms):
    ref, res = arms["positive"]
    pos, frac, shift, esd = _lowest(ref)
    assert pos == pytest.approx(8.9, abs=0.1) and frac == pytest.approx(1.0)
    assert shift < -3.0 * esd, (shift, esd)
    (d,) = _findings(res)
    assert d.level == "warning"
    assert d.value == pytest.approx(shift)
    assert d.where[:2] == ["instrument.geometry.axial_sl", "instrument.geometry.axial_hl"]
    moments = d.where[2:]
    assert moments and all(w.startswith("phases.0.atoms.") and w.endswith(".moment")
                           for w in moments), d.where
    assert "(0 0 1) " in d.message and "1 magnetic-only line of phase 0 does" in d.message
    assert "not determinable from this sample's nuclear-only lines" in d.message
    assert "held at 0" in d.message and "predicts" in d.message


def test_the_message_names_a_position_shift_and_not_a_centroid(arms):
    """Yue's review of #1493: the number is the best-fit rigid shift of the drawn
    profile, which on an asymmetric line is not the obs - calc centroid."""
    (d,) = _findings(arms["positive"][1])
    assert "position shift" in d.message
    assert "centroid" not in d.message.lower()


def test_the_suggestion_follows_whether_an_asymmetry_is_already_drawn(arms):
    """Held at 0, nothing was set and the first advice is to take it from a
    standard; with the apertures set the finding cannot know where they came
    from, so it must not call them uncalibrated or tell the reader to take
    them from a standard as if none were.  Fails on the one-text suggestion."""
    (held,) = _findings(arms["positive"][1])
    (given,) = _findings(arms["set"][1])
    assert "held at 0" in held.message
    assert held.suggestion.startswith("Take the axial asymmetry from a standard")
    assert "held at S/L 0.03, H/L 0.03" in given.message
    assert not given.suggestion.startswith("Take the axial asymmetry")
    assert "the held values came from" in given.suggestion
    assert "Only a standard" not in given.suggestion
    # the numbers are the same finding's: with the asymmetry set, the lowest
    # line sits within three esds of the drawn one
    assert abs(given.value) < 3.0 * _lowest(arms["set"][0])[3]


FIRING_ARMS = ("positive", "null", "set", "refined", "refined_to_zero",
               "lebail_zero_moments", "pawley_zero_moments")


def test_one_level_in_every_state_and_a_warning_under_the_magnetic_deliverable(arms):
    """The ruling on #1493: one response, ``warning``, whatever the apertures'
    state (held at 0, set and held, freed apart, tied, ended on the bound),
    since a level that followed the state is one code at two levels, which
    ``test_audit_table`` refuses.  The likeliest misuse is a fit with the
    apertures held at a file's values (the ``set`` arm), quoted as a moment.
    ``level_under`` must read the finding as a warning under the magnetic
    deliverable, so ``where`` names the moments; the positive arm shows the
    apertures alone would read ``info`` there."""
    from rietx.schemas.results import level_under

    for arm in FIRING_ARMS:
        (d,) = _findings(arms[arm][1])
        assert d.level == "warning", arm
        assert level_under(d, "magnetic") == "warning", arm
        apertures_only = d.model_copy(update={"where": d.where[:2]})
        assert level_under(apertures_only, "magnetic") == "info", arm


def test_every_suggestion_names_the_tied_lowest_line_test(arms):
    """Each branch carries the one check measured on #1090's two samples: one
    tied S/L = H/L, judged on the lowest line's FWHM, eta and position, adopted
    where the three agree and otherwise quoted as a systematic on the moment.
    Fails on the standard-only advice the branches gave before."""
    for arm in FIRING_ARMS:
        (d,) = _findings(arms[arm][1])
        assert "one tied S/L = H/L" in d.suggestion, (arm, d.suggestion)
        assert "FWHM, pseudo-Voigt eta and position" in d.suggestion, arm
        assert "systematic on the moment" in d.suggestion, arm
        assert "(not Rwp)" in d.suggestion, arm


def _derivative_error(arms, step):
    """Largest relative gap between the position derivative at ``step`` and at a
    10x smaller one, over every line of the fit with the axial apertures live."""
    ref, _ = arms["set"]
    model, values = ref._model, ref._answer["values"]
    sigma = np.asarray(model.sigma, dtype=float)
    old = M._SHIFT_STEP_FWHM
    try:
        # the derivative is drawn on first use, so it is read inside the step
        M._SHIFT_STEP_FWHM = step / 10.0
        fine = [M._derivative(ln) for ln in M._phase_lines(model, values, 0, sigma)]
        M._SHIFT_STEP_FWHM = step
        coarse = [M._derivative(ln) for ln in M._phase_lines(model, values, 0, sigma)]
    finally:
        M._SHIFT_STEP_FWHM = old
    assert len(fine) == len(coarse) > 10
    return max(float(np.max(np.abs(a - b)) / np.max(np.abs(b)))
               for a, b in zip(coarse, fine))


def test_the_derivative_step_is_converged_to_a_millionth_with_the_asymmetry_live(arms):
    """Yue's review of #1493: ``_SHIFT_STEP_FWHM`` earns tier 1 by a stated bar.
    With S/L = H/L = 0.03 (the Finger-Cox-Jephcoat tail live) the column at the
    shipped 1e-4 differs from the one at 1e-5 by less than 1e-6 of its peak on
    every line (measured about 6e-8).  The positive arm: a step of 1e-3 misses the
    same bar (about 2e-6), so the test can fail."""
    assert ASYMMETRY > 0.0
    assert _derivative_error(arms, M._SHIFT_STEP_FWHM) < 1e-6
    assert _derivative_error(arms, 1e-3) > 1e-6


def test_with_no_asymmetry_anywhere_the_geometry_still_fires_and_the_shift_is_noise(arms):
    ref, res = arms["null"]
    pos, _, shift, esd = _lowest(ref)
    assert pos == pytest.approx(8.9, abs=0.1)
    assert abs(shift) < 3.0 * esd, (shift, esd)
    (d,) = _findings(res)
    assert d.value == pytest.approx(shift)


def test_a_nuclear_lowest_line_and_a_pattern_with_no_moment_are_silent(arms):
    ref, res = arms["above"]
    pos, frac, _, _ = _lowest(ref)
    assert pos > 12.0 and frac < 0.05
    assert not _findings(res)
    assert not _findings(arms["paramagnetic"][1])


def test_apertures_refined_in_this_fit_are_named_refined_and_not_held(arms):
    """Our pre-review of #1493: the item-3 branch read the apertures' values,
    not whether the fit moved them.  Freed and refined to the truth's 0.03,
    the suggestion said it "cannot tell whether" they were refined on these
    lines; freed and ended on the bound, the message said "held at 0".  Both
    arms fail on the value-only branch."""
    (refined,) = _findings(arms["refined"][1])
    ref = arms["refined"][0]
    geo = ref.instrument.geometry
    assert geo.axial_sl.value == pytest.approx(ASYMMETRY, abs=0.005)
    assert geo.axial_hl.value == pytest.approx(ASYMMETRY, abs=0.005)
    # the text is checked against the values the fit returned, not a literal:
    # where the solver stops inside the 0.005 band moves with the platform
    # (Yue's review of #1493, before-merge item 1: Linux ended at S/L 0.02841)
    assert f"S/L was refined to {geo.axial_sl.value:.4g}" in refined.message
    assert f"H/L was refined to {geo.axial_hl.value:.4g}" in refined.message
    assert "held" not in refined.message
    assert refined.suggestion.startswith(
        "Before quoting the moment, refine the asymmetry as one tied")
    assert "cannot tell" not in refined.suggestion
    (zero,) = _findings(arms["refined_to_zero"][1])
    geo = arms["refined_to_zero"][0].instrument.geometry
    # H/L is tied to S/L, so it moved with it: refined, not held.  The text is
    # asserted against the returned values, as the first arm is: on main since
    # WP-1955 a stage that frees an aperture from its start does not land
    # exactly on the bound (Yue's review of #1493, round 3, item 2)
    assert (f"S/L was refined to {geo.axial_sl.value:.4g} "
            f"and H/L was refined to {geo.axial_hl.value:.4g}") in zero.message
    assert "held at 0" not in zero.message
    assert zero.suggestion.startswith(
        "Before quoting the moment, refine the asymmetry as one tied")


@pytest.mark.parametrize("mode", ["lebail", "pawley"])
def test_a_magnetic_only_line_stays_magnetic_at_zero_moments(arms, mode):
    """Yue's review of #1493, before-merge item 1: with every moment at 0 the
    fraction read at the current moments was 0/0, taken as 0, so in a Le Bail
    fit the magnetic (0 0 1), whose intensity is extracted anyway, passed the
    nuclear-only cut and silenced the finding.  The stated group's
    anti-centring says the row has no nuclear structure factor whatever the
    moments.  Fails on the moment-read fraction (frac 0.000, silent)."""
    ref, res = arms[f"{mode}_zero_moments"]
    assert all(v == 0.0 for k, v in ref._answer["values"].items()
               if ".moment.dof" in k)
    pos, frac, shift, esd = _lowest(ref)
    assert pos == pytest.approx(8.9, abs=0.1)
    assert frac == 1.0
    assert shift < -3.0 * esd, (shift, esd)
    (d,) = _findings(res)
    assert "at 8.88 deg (0 0 1)" in d.message and d.value == pytest.approx(shift)


@pytest.mark.parametrize("mode", ["lebail", "pawley"])
def test_the_tick_rows_agree_with_the_finding_at_zero_moments(arms, mode):
    """Yue's review of #1493, before-merge item 3: the tick builder had its own
    0/0 fraction, so at zero moments the magnetic (0 0 1) drew on the nuclear
    tick row while the finding called it magnetic-only.  Both now read
    ``_magnetic_fraction``.  Fails on the tick builder's own fraction (the
    8.88 deg tick is on the nuclear row)."""
    _, res = arms[f"{mode}_zero_moments"]
    (nuc_key,) = [k for k in res.ticks if not k.endswith("(magnetic)")]
    mag = np.asarray(res.ticks[f"{nuc_key} (magnetic)"], dtype=float)
    nuc = np.asarray(res.ticks[nuc_key], dtype=float)
    assert np.any(np.abs(mag - 8.88) < 0.1), mag[:5]
    assert not np.any(np.abs(nuc - 8.88) < 0.1), nuc[:5]


def test_the_anti_centring_rows_are_the_odd_l_rows_of_the_child():
    """The a,b,2c child's anti-centring {1 | 0 0 1/2}' leaves no nuclear
    structure factor on odd l, and only there: the exact test, no tolerance."""
    from rietx.crystallography.magnetic.scattering import anti_centring_absences

    group = G.child_phase().magnetic_symmetry.group()
    hkl = np.array([[0, 0, 1], [0, 0, 2], [0, 1, 1], [1, 1, 0], [1, 0, 3],
                    [0, 2, 4], [-1, 2, -5]])
    assert anti_centring_absences(group, hkl).tolist() == [
        True, False, True, False, True, False, True]
    # a group with no anti-centring forbids nothing this way
    plain = rx.Structure(phases=[G.parent()]).phases[0]
    assert plain.magnetic_symmetry is None or not anti_centring_absences(
        plain.magnetic_symmetry.group(), hkl).any()


def test_a_time_of_flight_model_is_skipped_not_raised_on():
    """Yue's review of #1493, round 3, item 1: a ``CompiledTOFModel`` answers
    ``.tt`` by raising ``ValueError``, which ``getattr``'s default does not
    catch, so the finding (called by every ``_build_result``) broke every TOF
    fit.  Fails on the ``getattr(model, "tt", None)`` guard."""
    from rietx.report.magnetic import low_angle_asymmetry_findings

    class Bank:
        axis = "tof"
        phases = [object()]

        @property
        def tt(self):
            raise ValueError("a 2theta-only accessor and this model is a TOF bank")

    assert low_angle_asymmetry_findings(Bank(), {}) == []


def test_an_anti_centring_absence_is_tested_on_every_member_of_the_orbit():
    """Yue's review of #1493, round 3, item 4: a row is a whole Laue orbit of
    the stated group and F_N is one magnitude on all of it, so the row is absent
    if any member fails h.t in Z.  t = (1/2, 0, 0) and the Pm-3m orbit of
    (0 2 1): the representative passes, (1 2 0) and (1 0 2) fail.
    Fails on the representative-only test."""
    from fractions import Fraction as Fr
    from types import SimpleNamespace

    from rietx.crystallography.magnetic.scattering import anti_centring_absences
    from rietx.crystallography.symmetry import reflection_orbits
    from rietx.model.preferred_orientation import orbit_layout

    group = SimpleNamespace(centerings=[SimpleNamespace(
        time_reversal=-1, translation=(Fr(1, 2), Fr(0), Fr(0)))])
    hkl = np.array([[0, 2, 1], [0, 0, 2]])
    members, seg, _ = orbit_layout(reflection_orbits("P m -3 m", hkl))
    assert anti_centring_absences(group, hkl).tolist() == [False, False]
    assert anti_centring_absences(group, hkl, members, seg).tolist() == [True, False]


def _stub_findings(monkeypatch, rows, merged=()):
    """The finding on a stand-in model whose seen lines are ``rows``, given as
    ``(position, magnetic fraction, shift, esd)`` in degrees, all of phase 0;
    the rows numbered in ``merged`` also hold a nuclear line of phase 1.
    Only the wording is under test, so the line reading is replaced."""
    from types import SimpleNamespace

    from rietx.report.magnetic import low_angle_asymmetry_findings

    phase = SimpleNamespace(magnetic=SimpleNamespace(n_dofs=lambda j: 3),
                            sites=SimpleNamespace(n_asym=1),
                            atom_bases=("phases.0.atoms.Ni",))
    tt = np.linspace(5.0, 150.0, 11)
    model = SimpleNamespace(phases=[phase], tt=tt, sigma=np.ones_like(tt),
                            y_obs=np.zeros_like(tt))
    lines = [((0,), pos, 0.2, frac, shift, esd,
              [(0, (0, 0, k + 1)), *([(1, (0, 0, 1))] if k in merged else [])])
             for k, (pos, frac, shift, esd) in enumerate(rows)]
    monkeypatch.setattr(M, "_line_shifts", lambda *a, **k: lines)
    values = {"instrument.geometry.axial_sl": 0.0,
              "instrument.geometry.axial_hl": 0.0}
    return low_angle_asymmetry_findings(model, values, y_calc=np.zeros_like(tt))


def test_the_predicted_esd_is_positive_when_the_first_nuclear_line_is_above_90_deg(
        monkeypatch):
    """Yue's review of #1493, follow-up 4: cot 2theta is negative above 90 deg,
    so the prediction's value flips sign (rightly) and its esd must not.
    Fails on the unwrapped ``shape[1] * cot``, which printed "(-...)"."""
    import re

    (d,) = _stub_findings(monkeypatch, [(60.0, 1.0, -0.004, 0.001),
                                        (100.0, 0.0, 0.001, 0.001)])
    value, esd = re.search(r"predicts ([+-]\d+\.\d)\((-?\d+\.\d)\) mdeg",
                           d.message).groups()
    assert float(esd) > 0.0, d.message
    # A = -0.004 cot 60 / cot^2 60 = -6.93 mdeg; times cot 100 deg = +1.22 mdeg
    assert float(value) == pytest.approx(1.2, abs=0.05), d.message


def test_a_half_magnetic_line_below_the_anchor_is_named_and_not_denied(monkeypatch):
    """Yue's review of #1493, follow-up 5: the anchor skips half-magnetic lines,
    so a mixed line below it is partly nuclear, and "No nuclear line the data
    sees lies below X" was false.  The message says nuclear-only and names the
    mixed line; the line still neither anchors nor fires.  Fails on the old
    wording."""
    (d,) = _stub_findings(monkeypatch, [(9.0, 1.0, -0.03, 0.001),
                                        (12.3, 0.4, -0.01, 0.002),
                                        (17.8, 0.0, -0.002, 0.001)])
    assert "No nuclear line" not in d.message
    assert "No nuclear-only line the data sees lies below 17.80 deg" in d.message
    assert ("A half-magnetic line also lies there, partly nuclear: "
            "12.30 deg (0 0 2), 40 % magnetic") in d.message, d.message
    assert "The first nuclear-only line, at 17.80 deg" in d.message
    assert "1 magnetic-only line of phase 0 does" in d.message
    assert d.value == pytest.approx(-0.03)
    # with no half-magnetic line below the anchor, nothing is added
    (plain,) = _stub_findings(monkeypatch, [(9.0, 1.0, -0.03, 0.001),
                                            (17.8, 0.0, -0.002, 0.001)])
    assert "half-magnetic" not in plain.message


@pytest.mark.parametrize("gap", [1e-5, 1e-12])
def test_two_near_coincident_lines_are_both_kept_and_solved_singly(gap):
    """Yue's review of #1493, follow-up 6: two near-coincident lines of
    different phases make the joint block near-singular without raising;
    ``inv`` returned a negative diagonal and the ``v > 0`` filter dropped one
    line with no note, so a nuclear impurity line under the magnetic one
    could go missing.  Both lines now come back, each solved on its own.
    Fails on main, which returned one row at both gaps (measured on macOS
    arm64)."""
    from rietx.report.magnetic import _solve_shifts

    tt = np.linspace(8.0, 10.0, 401)
    sigma = np.full(len(tt), 10.0)

    def line(pos, amp):
        s = 0.2 / 2.3548
        y = amp * np.exp(-0.5 * ((tt - pos) / s) ** 2)
        return {"pos": pos, "fwhm": 0.2, "i0": 0, "y": y,
                "dy": y * (tt - pos) / s ** 2}

    magnetic, nuclear = line(9.0, 1000.0), line(9.0 + gap, 300.0)
    r = np.random.default_rng(SEED).normal(0.0, 10.0, len(tt))
    rows = _solve_shifts(tt, r, sigma, [magnetic, nuclear], 8.0, 10.0)
    assert [ln["pos"] for ln, _, _ in rows] == [9.0, 9.0 + gap]
    for ln, shift, esd in rows:
        ((_, alone, alone_esd),) = _solve_shifts(tt, r, sigma, [ln], 8.0, 10.0)
        # a block singular to roundoff is solved one line at a time, exactly
        # (1e-12 on macOS arm64 and Linux).  At 1e-5 the block is only
        # ill-conditioned: macOS rounding takes the same fallback, Linux
        # returns the joint solution (shift 5.1 deg, esd 1.9 deg against
        # 1e-4 deg alone, measured in CI on 2026-12-14), so the claim held
        # on both is that no line is lost and the pair's doubt is in its esd.
        assert esd >= alone_esd
        if gap < 1e-9:
            assert (shift, esd) == (alone, alone_esd)


def _finding_on(phases):
    """The finding on ``phases``, compiled on Poisson counts drawn from them,
    with nothing fitted."""
    from rietx.model.forward import compile_model
    from rietx.params.vector import ParameterTable
    from rietx.report.magnetic import low_angle_asymmetry_findings

    def compiled(counts):
        st, ins = rx.Structure(phases=phases), G.instrument()
        table = ParameterTable(st, ins)
        table.set_vary(["*"], False)
        data = rx.PatternData(two_theta=G.TWO_THETA.tolist(),
                              intensity=counts.tolist(),
                              sigma=np.sqrt(np.maximum(counts, 1.0)).tolist())
        return (compile_model(st, ins, data,
                              moving_paths=set(table.moving_paths)),
                table.decode(table.x0()))

    model, values = compiled(np.ones(len(G.TWO_THETA)))
    mean = np.asarray(model.evaluate(values), dtype=float)
    counts = np.random.default_rng(SEED).poisson(mean).astype(float)
    model, values = compiled(counts)
    return model, values, low_angle_asymmetry_findings(model, values)


_MAGNETIC_001 = 8.87501  # the child's (0 0 1), read off _phase_lines


def _with_impurity(gap: float, scale: float):
    """The finding on the CrSBr child plus a one-atom P4/mmm impurity whose
    (0 0 1) is put ``gap`` degrees from the magnetic (0 0 1), compiled on
    Poisson counts drawn from the pair, with nothing fitted."""
    import math

    from rietx.schemas.common import Parameter
    from rietx.schemas.structure import Atom, Cell, Phase

    c = G.LAMBDA / (2.0 * math.sin(math.radians((_MAGNETIC_001 + gap) / 2.0)))
    impurity = Phase(
        name="impurity", space_group="P 4/m m m",
        cell=Cell(**{n: Parameter(value=v) for n, v in zip(
            ("a", "b", "c", "alpha", "beta", "gamma"),
            (3.0, 3.0, c, 90.0, 90.0, 90.0), strict=True)}),
        atoms=[Atom(label="Ni", species="Ni", x=Parameter(value=0.0),
                    y=Parameter(value=0.0), z=Parameter(value=0.0),
                    biso=Parameter(value=0.5))])
    impurity.scale.value = scale
    model, values, found = _finding_on([G.child_phase(), impurity])
    (first, *_) = M._phase_lines(model, values, 1,
                                 np.asarray(model.sigma, dtype=float))
    assert first["pos"] - _MAGNETIC_001 == pytest.approx(gap, abs=2e-6)
    return found


@pytest.mark.parametrize(("scale", "fires"), [(1e-3, True), (1.0, False)])
def test_a_coinciding_line_of_another_phase_decides_the_same_either_side(
        scale, fires):
    """Yue's review of #1493, follow-up 6, as ruled: lines of different
    phases within ``VALIDITY_RADIUS_FWHM`` · FWHM are one line, whose
    intensity-weighted magnetic fraction decides.  A nuclear impurity line
    1e-5 deg above or below the magnetic (0 0 1) gives the same answer: a
    weak one (the merged line 96 % magnetic) fires both ways, a strong one
    (3 % magnetic, so the anchor) is silent both ways.  Fails on main, where
    the line sorting first decided: the weak impurity below silenced it and
    the strong one above let it fire."""
    above, below = _with_impurity(1e-5, scale), _with_impurity(-1e-5, scale)
    assert bool(above) is bool(below) is fires, (above, below)
    if fires:
        # two patterns, the impurity 2e-5 deg apart: the shifts agree to 1e-5 deg
        assert above[0].value == pytest.approx(below[0].value, abs=1e-5)
        assert "below 17.80 deg" in above[0].message
        assert "below 17.80 deg" in below[0].message
        # the same message and moments either side; the impurity's nuclear
        # (0 0 1) is printed as its own, and its phase carries no moment
        assert above[0].message == below[0].message
        assert above[0].where == below[0].where
        assert "1 magnetic-only line of phase 0 does" in above[0].message
        assert "phase 0 (0 0 1) + phase 1 (0 0 1)" in above[0].message
        assert not any(p.startswith("phases.1.") for p in above[0].where)


def _two_magnetic(gap: float):
    """The finding on two copies of the CrSBr child at equal scale, the
    second's magnetic (0 0 1) put ``gap`` degrees from the first's."""
    import math

    second = G.child_phase()
    second.name = "second"
    d0 = G.LAMBDA / (2.0 * math.sin(math.radians(_MAGNETIC_001 / 2.0)))
    d1 = G.LAMBDA / (2.0 * math.sin(math.radians((_MAGNETIC_001 + gap) / 2.0)))
    second.cell.c.value *= d1 / d0
    return _finding_on([G.child_phase(), second])[2]


def test_a_merged_line_of_two_magnetic_phases_names_both_either_side():
    """A merged line of two magnetic phases names every phase drawing
    magnetic intensity in it, and ``where`` holds the moments of both: the
    shift is solved on the summed profile, so it lands on each moment (the
    reading of the ruling that ``where`` adds the moments of the sites whose
    magnetic-only lines carry the shift).  Two copies of the child at equal
    scale, 1e-5 deg apart either way.  Fails on the build before this one,
    where the member drawing the most magnetic intensity owned the line: one
    phase was named, and which one turned on the sign of the gap.  The
    control: 1 deg apart the lines are two, one per phase, and both phases
    are named there too."""
    import re

    (above,), (below,) = _two_magnetic(1e-5), _two_magnetic(-1e-5)
    for f in (above, below):
        moments = {p.split(".atoms.")[0] for p in f.where if p.endswith(".moment")}
        assert moments == {"phases.0", "phases.1"}, f.where
        assert "1 magnetic-only line of phases 0, 1 does" in f.message, f.message
        assert "phase 0 (0 0 1) + phase 1 (0 0 1)" in f.message, f.message
    # the two patterns are drawn apart (every line of the second copy moves
    # 2e-5 deg), so the anchor's shift may differ in its last printed digit;
    # every word, phase and hkl must not, and the shifts agree to 1e-5 deg
    assert re.sub(r"\d", "#", above.message) == re.sub(r"\d", "#", below.message)
    assert above.where == below.where
    assert above.value == pytest.approx(below.value, abs=1e-5)
    (apart,) = _two_magnetic(1.0)
    assert "2 magnetic-only lines of phases 0, 1 do" in apart.message, apart.message
    assert "+ phase" not in apart.message


def test_a_nuclear_line_of_a_magnetic_phase_adds_no_moment_to_a_merged_line():
    """The second copy's (0 0 2), a nuclear line whose magnetic structure factor
    is round-off (a fraction of 1e-29), put under the first's magnetic
    (0 0 1): only the first phase draws magnetic intensity there.  A fraction
    tested against zero named both phases, with the moments of both."""
    import math

    second = G.child_phase()
    second.name = "second"
    second.scale.value *= 2.0
    second.cell.c.value = 2.0 * G.LAMBDA / (
        2.0 * math.sin(math.radians((_MAGNETIC_001 + 1e-5) / 2.0)))
    model, values, _ = _finding_on([G.child_phase(), second])
    lines = M._line_shifts(model, values, np.zeros(len(model.tt)),
                           np.asarray(model.sigma, dtype=float))
    (line,) = [ln for ln in lines if abs(ln[1] - _MAGNETIC_001) < 1e-3]
    assert [h for _, h in line[6]] == [(0, 0, 1), (0, 0, 2)]  # they did merge
    assert line[0] == (0,)  # what ``where`` and "of phase" are read from


def test_the_message_says_which_lines_it_read_as_one_and_whose_each_is():
    """The finding says no nuclear-only line lies there and then lists one,
    the impurity's (0 0 1) under the magnetic line, so it says that the two
    are read as one line and how magnetic that line is.  Where the listed
    lines are of several phases, each reflection carries its phase, merged
    or not; one phase's lines print as they did."""
    (weak,) = _with_impurity(1e-5, 1e-3)
    assert ("The line at 8.88 deg is lines of phases 0, 1 too close to tell apart, "
            "read as one line, 97 % magnetic.") in weak.message, weak.message
    (apart,) = _two_magnetic(1.0)
    assert "8.88 deg phase 0 (0 0 1)" in apart.message, apart.message
    assert "9.88 deg phase 1 (0 0 1)" in apart.message
    assert "read as one line" not in apart.message
    (alone,) = _finding_on([G.child_phase()])[2]
    assert "8.88 deg (0 0 1)" in alone.message, alone.message


def test_every_merged_line_below_the_anchor_says_it_is_one(monkeypatch):
    """Not only the first four magnetic-only ones: a half-magnetic line, and a
    fifth line that is only counted ("and 1 more"), can hold the nuclear line
    the opening sentence seems to deny.  A share just under 1 does not print as
    100 % for a line with a nuclear reflection in it."""
    rows = [(8.0 + k, 1.0, -0.01, 0.001) for k in range(4)]
    rows += [(12.0, 0.9964, -0.01, 0.001), (13.0, 0.41, -0.01, 0.001),
             (17.8, 0.0, -0.002, 0.001)]
    (d,) = _stub_findings(monkeypatch, rows, merged=(4, 5))
    one = "is lines of phases 0, 1 too close to tell apart, read as one line,"
    assert "and 1 more" in d.message
    assert f"The line at 12.00 deg {one} over 99 % magnetic." in d.message, d.message
    assert f"The line at 13.00 deg {one} 41 % magnetic." in d.message
    (plain,) = _stub_findings(monkeypatch, rows)
    assert "read as one line" not in plain.message
    assert "over 99 %" not in plain.message


def test_lines_of_one_phase_are_not_grouped_twice():
    """The ruling groups lines of *different* phases.  One phase's lines were
    grouped by its reflections, and two of its line centres (intensity-
    weighted) can still fall within 0.4 FWHM of each other; they stay two.
    The positive arm: without the phases, the same three positions merge."""
    pos, fwhm, t = [10.0, 10.05, 10.06], [0.2, 0.2, 0.2], [9.0] * 3
    assert M._one_line_groups(pos, fwhm, range(3)) == [[0, 1, 2]]
    assert M._coinciding_groups(pos, fwhm, [0, 0, 0], t) == [[0], [1], [2]]
    # two lines of one phase are never a pair; a third phase's seen line within
    # reach of both still connects them
    assert M._coinciding_groups(pos, fwhm, [0, 0, 1], t) == [[0, 1, 2]]
    # out of reach of the first, the second pair is alone
    assert M._coinciding_groups([10.0, 10.05, 10.2], fwhm, [0, 0, 1],
                                t) == [[0], [1], [2]]


def test_a_line_too_weak_to_see_does_not_join_two_resolved_lines():
    """A third line midway between two the data resolve (0.12 apart, radius
    0.08) is within reach of both.  Seen, it chains them; not seen, it belongs
    to each of them and joins neither to the other."""
    pos, fwhm, phase = [10.0, 10.06, 10.12], [0.2, 0.2, 0.2], [0, 2, 1]
    assert M._coinciding_groups(pos, fwhm, phase, [9.0] * 3) == [[0, 1, 2]]
    weak = [9.0, 1.0, 9.0]
    assert M._coinciding_groups(pos, fwhm, phase, weak) == [[0, 1], [1, 2]]
    assert M._coinciding_groups(pos[::-1], fwhm, phase[::-1], weak) == [[0, 1], [1, 2]]
    # within reach of each other: one group with the weak line in it
    assert M._coinciding_groups([10.0, 10.02, 10.04], fwhm, phase, weak) == [[0, 1, 2]]


def test_weak_lines_count_by_their_sum_and_none_counts_twice():
    """Two weak lines within reach are one group.  A weak line already part of
    a seen group takes no further weak line with it: a second, out of the seen
    line's reach, would otherwise make a sum holding the first one twice.  In
    a chain of weak lines the strongest takes its partner, whatever the order."""
    pos, fwhm = [10.0, 10.06], [0.2, 0.2]
    assert M._coinciding_groups(pos, fwhm, [0, 1], [2.0, 2.0]) == [[0, 1]]
    assert M._coinciding_groups([10.0, 10.06, 10.11], [0.2] * 3, [0, 1, 2],
                                [9.0, 2.5, 1.0]) == [[0, 1], [2]]
    chain, t = [9.95, 10.0, 10.06], [1.5, 2.6, 1.4]
    assert M._coinciding_groups(chain, [0.2] * 3, [0, 1, 2], t) == [[0, 1], [2]]
    assert M._coinciding_groups(chain[::-1], [0.2] * 3, [2, 1, 0],
                                t[::-1]) == [[0], [1, 2]]


@pytest.mark.parametrize(("strong", "faint_magnetic", "fires"),
                         [("magnetic", False, True), ("nuclear", True, False)])
def test_two_weak_lines_beside_a_seen_one_do_not_become_a_line_of_their_own(
        strong, faint_magnetic, fires):
    """A weak line in the radius of a seen line and a second one, further out,
    within the radius of the first only: the pair passed the bar on a sum that
    counted the first twice, and as the lowest line decided the finding
    (silent for two faint nuclear lines below a magnetic one, firing for two
    faint magnetic lines below a nuclear one)."""
    anchor = _impurity(17.0 - _MAGNETIC_001, 0.1, "anchor")
    if not faint_magnetic:
        extra = [G.child_phase(), _impurity(-0.06, 4e-4, "w1"),
                 _impurity(-0.11, 1e-4, "w2")]
    else:
        extra = [_impurity(0.0, 0.1, "strong"), _copy_at(-0.06, 0.026, "w1"),
                 _copy_at(-0.11, 0.006, "w2")]
    found, lines = _on_one_line(*extra, anchor)
    assert bool(found) is fires, (strong, [(ln[1], ln[3], ln[6]) for ln in lines])
    assert len([ln for ln in lines if ln[1] < 9.5]) == 1


@pytest.mark.parametrize("scale", [1e-9, 1e-6, 1e-3])
@pytest.mark.parametrize("order", ["between_last", "between_first"])
def test_a_phase_that_draws_nothing_does_not_silence_the_finding(scale, order):
    """Yue's review of this change: the magnetic (0 0 1) and a strong nuclear
    line 0.12 deg above it (outside the radius) fire.  A third phase with a
    line midway, at a scale the data do not see, joined the two into one
    nuclear line and silenced the finding."""
    def run(gap, with_third=True):
        third = [_impurity(gap, scale, "third")] if with_third else []
        strong = [_impurity(0.12, 0.3, "strong")]
        extra = strong + third if order == "between_last" else third + strong
        return _on_one_line(G.child_phase(), *extra)

    absent = run(0.06, with_third=False)[0]
    assert absent
    for gap in (0.06 - 1e-5, 0.06, 0.06 + 1e-5):
        found, lines = run(gap)
        assert found, (gap, scale)
        assert "1 magnetic-only line of phase 0 does" in found[0].message
        assert found[0].value == pytest.approx(absent[0].value, abs=1e-3)


# ---------------------------------------------------------------------------
# Lines of different phases are grouped first, by the narrower width, and the
# group is judged as a whole (the follow-up ruled on #2449)
# ---------------------------------------------------------------------------
def _on_one_line(*phases):
    """The finding and the line rows on ``phases`` (nothing fitted)."""
    model, values, found = _finding_on(list(phases))
    r = np.zeros(len(model.tt))
    return found, M._line_shifts(model, values, r, np.asarray(model.sigma, dtype=float))


def _impurity(gap, scale, name="impurity"):
    """A one-atom P4/mmm phase whose (0 0 1) sits ``gap`` degrees from the
    child's magnetic (0 0 1)."""
    import math

    from rietx.schemas.common import Parameter
    from rietx.schemas.structure import Atom, Cell, Phase

    c = G.LAMBDA / (2.0 * math.sin(math.radians((_MAGNETIC_001 + gap) / 2.0)))
    ph = Phase(
        name=name, space_group="P 4/m m m",
        cell=Cell(**{n: Parameter(value=v) for n, v in zip(
            ("a", "b", "c", "alpha", "beta", "gamma"),
            (3.0, 3.0, c, 90.0, 90.0, 90.0), strict=True)}),
        atoms=[Atom(label="Ni", species="Ni", x=Parameter(value=0.0),
                    y=Parameter(value=0.0), z=Parameter(value=0.0),
                    biso=Parameter(value=0.5))])
    ph.scale.value = scale
    return ph


def _copy_at(gap, scale=1.0, name="copy"):
    """The CrSBr child again, its magnetic (0 0 1) ``gap`` degrees away."""
    import math

    second = G.child_phase()
    second.name = name
    second.scale.value *= scale
    d0 = G.LAMBDA / (2.0 * math.sin(math.radians(_MAGNETIC_001 / 2.0)))
    d1 = G.LAMBDA / (2.0 * math.sin(math.radians((_MAGNETIC_001 + gap) / 2.0)))
    second.cell.c.value *= d1 / d0
    return second


def _broad_child(size=0.5):
    return G.child_phase(size=size)


def _same(a, b, tol=1e-5):
    """Two findings equal in every word, phase and moment (the shifts may
    differ in the digits the 2e-5 deg between the two drawn patterns moves)."""
    import re

    assert bool(a) is bool(b)
    if a:
        assert re.sub(r"\d", "#", a[0].message) == re.sub(r"\d", "#", b[0].message)
        assert a[0].where == b[0].where
        assert a[0].value == pytest.approx(b[0].value, abs=tol)


def test_lines_are_joined_by_the_narrower_width_and_in_no_order():
    """Two lines of different phases are one when they lie within 0.4 of the
    NARROWER line's width.  A sharp line 0.2 deg from a broad one is measured
    apart from it (its shift esd is the same beside it as alone), so the
    broader width's 0.22 deg must not merge them.  The pair is symmetric in
    its two lines and in the order they are listed.  The positive arm: at the
    broader width the same pair does merge."""
    pos, fwhm, phase = [8.675, 8.875], [0.17, 0.56], [1, 0]
    ok = [9.0, 9.0]
    assert M._coinciding_groups(pos, fwhm, phase, ok) == [[0], [1]]
    assert M._coinciding_groups(pos[::-1], fwhm[::-1], phase[::-1], ok) == [[0], [1]]
    assert M._coinciding_groups(pos, [0.56, 0.56], phase, ok) == [[0, 1]]
    assert M._coinciding_groups([8.875, 8.925], fwhm, phase, ok) == [[0, 1]]
    assert M._coinciding_groups([8.925, 8.875], fwhm[::-1], phase[::-1], ok) == [[0, 1]]


@pytest.mark.parametrize(("gap", "scale", "fires"),
                         [(-0.2, 1e-3, False), (0.2, 1e-2, True),
                          (0.1, 0.1, True)])
def test_a_sharp_line_beside_a_broad_magnetic_one_is_read_on_its_own(
        gap, scale, fires):
    """The broad magnetic line (FWHM 0.56, magnetic_lor_size 0.5) and a sharp
    nuclear impurity (0.17) 0.1 to 0.2 deg away: two lines, the sharp one
    read at its own shift, as the data measure it.  Below the magnetic line it
    is the nuclear anchor and the finding is silent; above it the magnetic
    line is the lowest and the finding comes.  At the broader width the pair
    was one line (0.73 magnetic in the first and 0.22 in the third case) that
    silenced the finding although the data tell them apart, and at gap -0.2
    it was a merged line with no nuclear line below it."""
    found, lines = _on_one_line(_broad_child(0.5 if gap != 0.1 else 0.3),
                                _impurity(gap, scale))
    near = [ln for ln in lines if abs(ln[1] - _MAGNETIC_001) < 0.35]
    assert len(near) == 2, [(ln[1], ln[3]) for ln in near]
    assert sorted(ln[3] for ln in near) == [0.0, 1.0]
    assert bool(found) is fires


@pytest.mark.parametrize("gap", [1e-5, -1e-5])
def test_a_weak_impurity_beside_a_broad_magnetic_line_decides_the_same_either_side(
        gap):
    """Found reviewing #2449: the magnetic line broadened
    (FWHM 0.56), a weak sharp impurity 1e-5 deg either side, and a strong
    nuclear line 0.12 deg above.  The first member's width set the radius, so
    the impurity below was silent and above it fired.  Within 0.4 of the
    narrower width (0.07 deg) the impurity joins the magnetic line either side
    and the strong line, 0.12 away, is its own: the same finding both ways."""
    found = _on_one_line(_broad_child(), _impurity(gap, 1e-3, "weak"),
                         _impurity(0.12, 0.3, "strong"))[0]
    other = _on_one_line(_broad_child(), _impurity(-gap, 1e-3, "weak"),
                         _impurity(0.12, 0.3, "strong"))[0]
    assert found and other
    _same(found, other)


def test_the_order_of_the_phases_decides_nothing_when_widths_differ():
    """Found reviewing #2449: a broad and a sharp magnetic phase on
    exactly one position and a strong nuclear line 0.12 deg above.  Listing
    the broad phase first set the radius to 0.22 deg and swallowed the strong
    line (silent); listing the sharp one first fired.  Both orders give the
    same finding."""
    def run(order):
        sharp = G.child_phase(scale=G.SCALE * 0.05)
        sharp.name = "sharp"
        phases = [_broad_child(), sharp]
        return _on_one_line(*(phases[::-1] if order else phases),
                            _impurity(0.12, 0.3, "strong"))[0]
    broad_first, sharp_first = run(False), run(True)
    assert broad_first and sharp_first
    assert broad_first[0].message.count("magnetic-only line") == \
        sharp_first[0].message.count("magnetic-only line")
    assert broad_first[0].where == sharp_first[0].where


@pytest.mark.parametrize("gap", [1e-5, -1e-5])
def test_a_faint_line_one_radius_away_does_not_cut_a_coinciding_pair(gap):
    """Found reviewing #2449: a faint magnetic phase 5e-6 deg inside one
    radius below the magnetic (0 0 1) and a strong nuclear line 1e-5 deg either
    side of it.  The radius ran from the group's first member, so the strong
    line below made one line of three (silent) and above it a pair cut apart
    (fired).  Connected pairs: three lines either side, the same finding."""
    radius = 0.4 * 0.1745981722
    faint = _copy_at(-radius + 5e-6, 0.05, "faint")
    a = _on_one_line(G.child_phase(), _impurity(gap, 0.1, "strong"), faint)
    b = _on_one_line(G.child_phase(), _impurity(-gap, 0.1, "strong"), faint)
    near = lambda lines: [ln for ln in lines if ln[1] < 9.5]  # noqa: E731
    assert len(near(a[1])) == len(near(b[1])) == 1
    assert [h[0] for h in near(a[1])[0][6]] == [0, 1, 2]
    _same(a[0], b[0])


@pytest.mark.parametrize("scale", [0.0027, 0.0025, 0.002])
def test_a_group_is_seen_as_a_whole_not_member_by_member(scale):
    """Found reviewing #2449: two magnetic phases on one position, each at
    t just under 3 (the bar), have the same summed profile as one phase at
    twice the scale (t about 5), which fires.  Each was tested alone first and
    dropped, so the pair was silent.  The pair's t is the sum's."""
    anchor = _impurity(17.0 - _MAGNETIC_001, 0.1, "anchor")
    together = _on_one_line(G.child_phase(scale=G.SCALE * 2 * scale), anchor)[0]
    pair = _on_one_line(G.child_phase(scale=G.SCALE * scale),
                        _copy_at(1e-5, scale, "second"), anchor)[0]
    assert together and pair
    # each alone is under the bar the sum passes
    model, values, _ = _finding_on([G.child_phase(scale=G.SCALE * scale), anchor])
    sigma = np.asarray(model.sigma, dtype=float)
    (alone,) = [ln for ln in M._phase_lines(model, values, 0, sigma)
                if abs(ln["pos"] - _MAGNETIC_001) < 0.02]
    y, i0 = alone["y"], alone["i0"]
    assert np.sqrt(np.sum((y / sigma[i0:i0 + len(y)]) ** 2)) < M.MIN_COEF_SIGNIFICANCE


def _fit_phases(make, mode, seed=SEED):
    """``make()`` phases fitted in ``mode`` (background free) on Poisson counts
    drawn from them; the model, answer values and the finding."""
    from rietx.model.forward import compile_model
    from rietx.params.vector import ParameterTable

    st, ins = rx.Structure(phases=make()), G.instrument()
    table = ParameterTable(st, ins)
    table.set_vary(["*"], False)
    ones = rx.PatternData(two_theta=G.TWO_THETA.tolist(),
                          intensity=np.ones(len(G.TWO_THETA)).tolist())
    mean = np.asarray(compile_model(st, ins, ones, moving_paths=set(table.moving_paths))
                      .evaluate(table.decode(table.x0())), dtype=float)
    counts = np.random.default_rng(seed).poisson(mean).astype(float)
    data = rx.PatternData(two_theta=G.TWO_THETA.tolist(), intensity=counts.tolist(),
                          sigma=np.sqrt(np.maximum(counts, 1.0)).tolist())
    ref = rx.Refinement(rx.Structure(phases=make()), G.instrument())
    res = ref.fit(data, mode=mode, plan=rx.RefinementPlan(stages=[rx.Stage(
        mode, ["instrument.background.c*"])]))
    return ref._model, ref._answer["values"], _findings(res)


@pytest.mark.parametrize("mode", ["lebail", "pawley"])
@pytest.mark.parametrize("seed", [1, SEED])
def test_a_line_with_no_known_share_neither_anchors_nor_is_called_magnetic(mode, seed):
    """Found reviewing #2449: the weak impurity's (0 0 1) 1e-5 deg either
    side of the magnetic (0 0 1), fitted in Le Bail or Pawley mode.  The fit
    puts the whole line's intensity on one of the two phases and none on the
    other, and which one is not in the data, so the answer flipped with a
    1e-5 deg shift (silent one side, firing the other, in either order of the
    phases).  The line has no known magnetic share: its fraction is nan, it is
    not the anchor and not magnetic-only, the message says that the share is
    not known, and as the lowest line it still brings the finding."""
    out = [_fit_phases(lambda g=g: [G.child_phase(), _impurity(g, 1e-3)], mode, seed)
           for g in (1e-5, -1e-5)]
    for model, values, found in out:
        (first, *_) = M._line_shifts(
            model, values, np.asarray(model.y_obs) - np.asarray(model.evaluate(values)),
            np.asarray(model.sigma, dtype=float))
        assert first[1] == pytest.approx(_MAGNETIC_001, abs=0.01)
        assert math.isnan(first[3]), first[3]
        assert [ip for ip, _ in first[6]] == [0, 1]
        (d,) = found
        assert "cannot be counted as one" in d.message, d.message
        assert "Lines of phases 0 and 1 meet at 8.88 deg" in d.message
        assert "(negative: observed at lower angle)" in d.message
        assert "the data here do not fix how their intensity is shared" in d.message
        assert "neither called magnetic nor taken as a nuclear-only line" in d.message
        assert "magnetic-only line" not in d.message
        assert "The first nuclear-only line, at 17.80 deg" in d.message
        assert "does" not in d.message.split("The first nuclear")[0]
        assert {p.split(".atoms")[0] for p in d.where if p.endswith(".moment")} == {"phases.0"}
    # two fits of patterns 2e-5 deg apart: the shifts agree well inside their esds
    _same(out[0][2], out[1][2], tol=1e-4)


@pytest.mark.parametrize("mode", ["lebail", "pawley"])
def test_two_magnetic_phases_on_one_line_keep_a_known_share_in_le_bail_and_pawley(mode):
    """The share is unknown only where the members' magnetic fractions differ.
    Two copies of the child 1e-5 deg apart are 100 % magnetic however the fit
    splits their intensity: the line is magnetic-only, the finding is the one
    a Rietveld fit gives, and both phases are named either side (the split put
    all of it on one phase, and ``where`` held that phase's moments only,
    whichever it was)."""
    for g in (1e-5, -1e-5):
        model, values, found = _fit_phases(
            lambda g=g: [G.child_phase(), _copy_at(g, 1.0, "second")], mode)
        (first, *_) = M._line_shifts(
            model, values, np.asarray(model.y_obs) - np.asarray(model.evaluate(values)),
            np.asarray(model.sigma, dtype=float))
        assert first[3] == 1.0 and first[0] == (0, 1)
        (d,) = found
        assert "1 magnetic-only line of phases 0, 1 does" in d.message, d.message
        assert {p.split(".atoms")[0] for p in d.where if p.endswith(".moment")} == {
            "phases.0", "phases.1"}
        assert "share is not known" not in d.message


def _member(phase, frac, *, indeterminate, empty=False, inten=1.0):
    y = np.zeros(0) if empty else np.ones(5) * inten
    return {"phase": phase, "empty": empty, "unknown": False,
            "indeterminate": indeterminate,
            "mag": (phase,) if frac > 0 else (), "pos": 9.0, "fwhm": 0.2,
            "frac": frac, "inten": 0.0 if empty else inten, "i0": 0, "y": y,
            "hkl": [(phase, (0, 0, 1))]}


def test_only_a_mixed_group_of_a_fit_that_extracts_intensities_has_no_share():
    """Members of one magnetic fraction (all nuclear, or all magnetic) have a
    known share however the split falls, and so does any group of Rietveld
    phases; a magnetic and a nuclear member with an extracted intensity do
    not.  An empty member (the line Le Bail left at no intensity) counts."""
    nuc, mag = 0.0, 1.0
    both = M._merged_line([_member(0, nuc, indeterminate=True),
                           _member(1, nuc, indeterminate=True, empty=True)])
    assert both["frac"] == 0.0 and not both["unknown"]
    both = M._merged_line([_member(0, mag, indeterminate=True),
                           _member(1, mag, indeterminate=True, empty=True)])
    assert both["frac"] == 1.0 and both["mag"] == (0, 1)
    rietveld = M._merged_line([_member(0, mag, indeterminate=False),
                               _member(1, nuc, indeterminate=False)])
    assert rietveld["frac"] == pytest.approx(0.5) and not rietveld["unknown"]
    for members in ([_member(0, mag, indeterminate=True),
                     _member(1, nuc, indeterminate=True, empty=True)],
                    [_member(0, nuc, indeterminate=True),
                     _member(1, mag, indeterminate=True, empty=True)],
                    [_member(0, mag, indeterminate=False),
                     _member(1, nuc, indeterminate=True)]):
        line = M._merged_line(members)
        assert math.isnan(line["frac"]) and line["unknown"]
        assert [ip for ip, _ in line["hkl"]] == [0, 1]
    # a split moves the share only between the members' own fractions: a range
    # inside one class is known (0 and 0.03 are both nuclear-only, 1 and 0.97
    # both magnetic-only, 0.3 and 0.6 both half-magnetic)
    for fa, fb, known in ((0.0, 0.03, True), (1.0, 0.97, True), (0.3, 0.6, True),
                          (0.0, 0.3, False), (0.6, 1.0, False), (0.0, 1.0, False)):
        line = M._merged_line([_member(0, fa, indeterminate=True),
                               _member(1, fb, indeterminate=True, empty=True)])
        assert line["unknown"] is not known, (fa, fb)
    # Rietveld members fix their own intensity: a strong magnetic one with a
    # faint nuclear one is 0.99 magnetic whatever an extracted magnetic member
    # takes, so the class is known; a nuclear extracted member can undo it
    line = M._merged_line([_member(0, mag, indeterminate=False, inten=100.0),
                           _member(1, nuc, indeterminate=False, inten=1.0),
                           _member(2, mag, indeterminate=True, empty=True)])
    assert not line["unknown"] and line["frac"] == pytest.approx(100 / 101)
    line = M._merged_line([_member(0, mag, indeterminate=False, inten=100.0),
                           _member(1, nuc, indeterminate=True, empty=True)])
    assert line["unknown"]


def test_the_message_of_a_line_with_no_share_in_the_cases_the_ruling_names(monkeypatch):
    """The lowest line, nothing nuclear-only below it: the finding comes and
    says the share is not known.  A nuclear-only line below it: the anchor, so
    silent.  Below a known magnetic-only line it is named beside it, and a
    half-magnetic line before it does not make it the lowest."""
    nan = float("nan")
    (d,) = _stub_findings(monkeypatch, [(9.0, nan, -0.001, 0.002),
                                        (17.8, 0.0, -0.002, 0.001)], merged=(0,))
    assert "the lowest line the data sees cannot be counted as one" in d.message
    assert "meet at 9.00 deg" in d.message
    assert d.message.count("share is not known") == 1
    assert d.message.count("(negative: observed at lower angle)") == 1
    (many,) = _stub_findings(monkeypatch, [(9.0 + k, nan, -0.001, 0.002)
                                           for k in range(6)], merged=range(6))
    assert "2 more lines of unknown magnetic share also lie there." in many.message
    assert "below the first nuclear" not in many.message
    assert "The first nuclear-only line, at 17.80 deg" in d.message
    assert d.value == pytest.approx(-0.001)
    assert _stub_findings(monkeypatch, [(5.0, 0.0, 0.0, 0.001),
                                        (9.0, nan, -0.001, 0.002)], merged=(1,)) == []
    assert _stub_findings(monkeypatch, [(9.0, 0.4, 0.0, 0.001),
                                        (10.0, nan, -0.001, 0.002),
                                        (17.8, 0.0, 0.0, 0.001)], merged=(1,)) == []
    (d,) = _stub_findings(monkeypatch, [(9.0, 1.0, -0.03, 0.001),
                                        (10.0, nan, -0.001, 0.002),
                                        (17.8, 0.0, 0.0, 0.001)], merged=(1,))
    assert "1 magnetic-only line of phase 0 does" in d.message
    assert "meet at 10.00 deg" in d.message and "is not known" in d.message
    assert d.message.count("(negative: observed at lower angle)") == 1
    assert d.value == pytest.approx(-0.03)


def _line_member(phase, frac, mode="rietveld"):
    return {**_member(phase, frac, indeterminate=mode != "rietveld"),
            "pawley": mode == "pawley"}


@pytest.mark.parametrize("swap", [False, True])
def test_one_pawley_phase_beside_rietveld_phases_with_their_own_lines(swap):
    """The share is known when one phase of the group is in Pawley mode and
    each Rietveld phase has a line of its own of the class it brings: the
    structure and the fit of those lines set the Rietveld part, and the
    Pawley phase takes the rest.  Two Pawley phases, Le Bail, and a Rietveld
    member with no own line of its class leave it unknown, in either order of
    the members."""
    def share(members, own):
        return M._merged_line(members[::-1] if swap else members, own)

    nuc_r, mag_p = _line_member(0, 0.0), _line_member(1, 1.0, "pawley")
    line = share([nuc_r, mag_p], {0: {"nuclear"}})
    assert not line["unknown"] and line["frac"] == pytest.approx(0.5)
    # two Pawley phases: nothing fixes the split
    both = [_line_member(0, 0.0, "pawley"), _line_member(1, 1.0, "pawley")]
    assert share(both, {0: {"nuclear"}, 1: {"magnetic"}})["unknown"]
    # Le Bail extracts every phase and has no esd
    lebail = [_line_member(0, 0.0), _line_member(1, 1.0, "lebail")]
    assert share(lebail, {0: {"nuclear"}})["unknown"]
    # no line of its own, or only one of the other class
    assert share([nuc_r, mag_p], {})["unknown"]
    assert share([nuc_r, mag_p], {0: {"magnetic"}})["unknown"]
    mag_r, nuc_p = _line_member(0, 1.0), _line_member(1, 0.0, "pawley")
    assert share([mag_r, nuc_p], {0: {"nuclear"}})["unknown"]
    assert not share([mag_r, nuc_p], {0: {"magnetic"}})["unknown"]
    # a half-magnetic member brings both, so needs both
    half = [_line_member(0, 0.5), nuc_p]
    assert share(half, {0: {"magnetic"}})["unknown"]
    assert not share(half, {0: {"nuclear", "magnetic"}})["unknown"]
    # every Rietveld phase of the group needs its own
    three = [nuc_r, _line_member(2, 0.0), mag_p]
    assert share(three, {0: {"nuclear"}})["unknown"]
    assert not share(three, {0: {"nuclear"}, 2: {"nuclear"}})["unknown"]


def test_own_lines_are_seen_lines_of_one_phase_of_one_class():
    sigma = np.ones(5)
    seen, faint = _line_member(0, 1.0), _line_member(0, 0.0)
    seen["y"], faint["y"] = np.full(5, 10.0), np.full(5, 0.1)
    half = _line_member(1, 0.5)
    half["y"] = np.full(5, 10.0)
    shared = [seen, _line_member(2, 0.0)]
    assert M._own_lines([[seen], [faint], [half]], sigma, 0.0, 90.0) == {
        0: {"magnetic"}}
    assert M._own_lines([shared], sigma, 0.0, 90.0) == {}
    # its window leaves the data: read by its tail, so not a line of its own
    assert M._own_lines([[seen]], sigma, 0.0, 9.1) == {}


def _shared_and_own(own_magnetic: bool, mode: str, order: str,
                    end: float = 41.2):
    """A magnetic Rietveld CrSBr child beside a P4/mmm phase whose (0 0 1)
    sits on the child's magnetic (0 0 1); the data keep the windows round that
    line and the child's nuclear (0 1 2), and its magnetic (0 1 3) too when
    ``own_magnetic``.  The finding's lines, on Poisson counts, nothing
    fitted beyond the background."""
    t = G.TWO_THETA
    windows = [(5.0, 12.0), (33.0, 38.0)] + ([(39.6, end)] if own_magnetic else [])
    tt = t[np.any([(t >= a) & (t <= b) for a, b in windows], axis=0)]
    child = G.child_phase()
    other = _impurity(0.0, 0.0094, "other")
    if mode == "pawley":
        other = other.model_copy(update={"intensities": "pawley"})
    phases = [child, other] if order == "rietveld_first" else [other, child]

    def data(y):
        return rx.PatternData(two_theta=tt.tolist(), intensity=y.tolist(),
                              sigma=np.sqrt(np.maximum(y, 1.0)).tolist())

    from rietx.model.forward import compile_model
    from rietx.params.vector import ParameterTable
    st, ins = rx.Structure(phases=[child, _impurity(0.0, 0.0094, "other")]
                           if order == "rietveld_first" else
                           [_impurity(0.0, 0.0094, "other"), child]), G.instrument()
    table = ParameterTable(st, ins)
    table.set_vary(["*"], False)
    mean = np.asarray(compile_model(st, ins, data(np.ones(len(tt))),
                                    moving_paths=set(table.moving_paths))
                      .evaluate(table.decode(table.x0())), dtype=float)
    counts = np.random.default_rng(SEED).poisson(mean).astype(float)
    ref = rx.Refinement(rx.Structure(phases=phases), G.instrument())
    fit_mode = "lebail" if mode == "lebail" else "rietveld"
    res = ref.fit(data(counts), mode=fit_mode, plan=rx.RefinementPlan(stages=[
        rx.Stage(fit_mode, ["instrument.background.c*"])]))
    model, values = ref._model, ref._answer["values"]
    r = np.asarray(model.y_obs) - np.asarray(model.evaluate(values))
    lines = _line_shifts(model, values, r, np.asarray(model.sigma, dtype=float))
    (first,) = [ln for ln in lines if abs(ln[1] - _MAGNETIC_001) < 0.05]
    return first, _findings(res)


@pytest.mark.parametrize("order", ["rietveld_first", "pawley_first"])
def test_a_nuclear_line_of_its_own_does_not_fix_a_magnetic_share(order):
    """Measured with free scale and moment: a Rietveld phase whose only seen
    magnetic line is shared with a Pawley phase lets the fit put the line on
    either, although its nuclear lines are its own (0 of 8 noise seeds
    reproduce the split, 8 of 8 with a second magnetic line of its own)."""
    first, found = _shared_and_own(False, "pawley", order)
    assert math.isnan(first[3]), first
    (d,) = found
    assert "do not fix how their intensity is shared" in d.message
    first, found = _shared_and_own(True, "pawley", order)
    assert first[3] > 0.5 and not math.isnan(first[3]), first
    assert not any("is not known" in d.message for d in found)


def test_an_own_line_centred_off_the_data_does_not_fix_the_share():
    """The child's (0 1 3) is at 40.62 deg: data ending at 40.5 deg hold its
    tail alone."""
    first, _ = _shared_and_own(True, "pawley", "rietveld_first", end=40.5)
    assert math.isnan(first[3]), first


def test_le_bail_leaves_a_shared_share_unknown_beside_an_own_line():
    first, _ = _shared_and_own(True, "lebail", "rietveld_first")
    assert math.isnan(first[3]), first
