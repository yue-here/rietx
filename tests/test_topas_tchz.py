"""A TOPAS ``TCHZ_Peak_Type(…)`` profile and radius read into an ``Instrument``
(WP-1455, issue #732): ``topas.read_topas_inp`` then ``topas.to_instrument``.

Two kinds of evidence. What TOPAS **computes** from a TCHZ call is checked
against TOPAS-64 v6's own Y_calc at zero cycles for two inputs of ours
(``tests/data/topas_tchz_nacl_xray_run1[01]*``, the case of
``tests/topas_export_cases.py::case_nacl_xray`` with the profile written as a
TCHZ call): the profile this reader builds must reproduce it, and the reading
that follows the Technical Reference's printed signature must not. The slot-4
fold into U and W is algebra, so it is checked as an identity across the 2θ
axis, to 1e-12.
"""

from __future__ import annotations

import re
from pathlib import Path

import numpy as np
import pytest

import rietx as rx
from rietx.io.projects import topas
from rietx.model.profiles.caglioti import gaussian_fwhm, lorentzian_fwhm
from tests.topas_export_cases import case_nacl_xray

DATA = Path(__file__).parent / "data"
#: As ``test_topas_whole_input.ORACLE_TOL``: TOPAS against rietx at zero
#: cycles, the largest |ΔY| over the largest Y. Measured 2.1e-3 (run 10) and
#: 2.5e-3 (run 11), the case's own floor (2.4e-3 with the pv equations).
ORACLE_TOL = 1e-2
RUN10 = (DATA / "topas_tchz_nacl_xray_run10.inp").read_text(encoding="utf-8")
TCHZ_LINE = re.compile(r"TCHZ_Peak_Type\([^)]*\)")


def _inp(tmp_path, text, name="case.inp"):
    path = tmp_path / name
    path.write_text(text, encoding="utf-8")
    return topas.read_topas_inp(path)


def _with_call(tmp_path, call, extra=""):
    """Run 10's input with its TCHZ call replaced, and ``extra`` cards added to
    the dataset."""
    text = TCHZ_LINE.sub(call, RUN10)
    if extra:
        text = text.replace("  convolution_step 3\n", f"  convolution_step 3\n{extra}\n")
    return _inp(tmp_path, text)


def _oracle(run, instrument):
    ref, _ = case_nacl_xray()
    x, y_topas = np.loadtxt(DATA / f"topas_tchz_nacl_xray_run{run}_ycalc.txt",
                            unpack=True)
    y = np.asarray(rx.Refinement(ref.fitted_structure, instrument,
                                 history=False).predict(x))
    return float(np.abs(y_topas - y).max() / y.max())


def _read(run):
    ref, _ = case_nacl_xray()
    model = topas.read_topas_inp(DATA / f"topas_tchz_nacl_xray_run{run}.inp")
    return model, topas.to_instrument(model, ref.fitted_instrument)


def _signature_reading(instrument, values):
    """The Technical Reference's printed ``(u, v, w, x, y, z)`` taken by
    position, with its formula's letters: slot 4 the tanθ Lorentzian, slot 5
    the 1/cosθ one, slot 6 the Z/cos²θ Gaussian. TOPAS 6 does not do this."""
    out = instrument.model_copy(deep=True)
    s1, s2, s3, s4, s5, s6 = values
    for name, value in dict(u=s1 + s6, v=s2, w=s3 + s6, y=s4, x=s5).items():
        param = getattr(out.profile, name)
        param.max = max(param.max, value + 1.0)
        param.value = value
    return out


@pytest.mark.parametrize("run", [10, 11])
def test_the_tchz_profile_is_what_topas_computes(run):
    """Slots 1-3 → U, V, W; slot 4 (Z/cos²θ) → U and W; slot 5 → Y (tanθ);
    slot 6 → X (1/cosθ), measured against TOPAS 6's own Y_calc. Run 11 swaps
    slots 4 and 5, so a reading that mixed them up passes at most one run."""
    model, inst = _read(run)
    err = _oracle(run, inst)
    assert err < ORACLE_TOL
    # positive arm: the printed signature's order is not what TOPAS computes
    arm = _oracle(run, _signature_reading(inst, model.tchz[0].values))
    assert arm > 4 * err          # measured 0.41 and 0.087 against 2.1e-3, 2.5e-3


def test_the_swap_arm_moves_the_answer():
    """Each run's own slots match its own Y_calc; run 10's slots do not match
    run 11's, so the comparison can see slots 4 and 5."""
    _, inst10 = _read(10)
    _, inst11 = _read(11)
    own = _oracle(11, inst11)
    assert _oracle(11, inst10) > 4 * own


def test_the_slots_map_by_position():
    model, inst = _read(10)
    (call,) = model.tchz
    assert call.phase == "NaCl"
    assert call.values == (0.004, -0.002, 0.003, 0.03, 0.008, 0.0015)
    assert call.vary == (False,) * 6
    got = {k: getattr(inst.profile, k).value for k in "uvwxy"}
    assert got == pytest.approx(dict(u=0.034, v=-0.002, w=0.033, x=0.0015, y=0.008),
                                rel=0, abs=1e-15)
    assert all(getattr(inst.profile, k).vary is False for k in "uvwxy")
    # the names are user labels: renaming the pairs moves nothing
    assert topas.tchz_widths(call.values) == pytest.approx(got, abs=1e-15)


def test_names_are_labels_and_flags_are_read(tmp_path):
    model = _with_call(tmp_path, "TCHZ_Peak_Type(pkz, 0.004, @, -0.002, !pkw, 0.003, "
                                 "pkx, 0.03, pky, 0.008`_0.0001, pku, 0.0015)")
    (call,) = model.tchz
    assert call.values == (0.004, -0.002, 0.003, 0.03, 0.008, 0.0015)
    assert call.vary == (True, True, False, True, True, True)
    ref, _ = case_nacl_xray()
    inst = topas.to_instrument(model, ref.fitted_instrument)
    assert inst.profile.u.value == pytest.approx(0.034)
    assert inst.profile.x.value == pytest.approx(0.0015)
    assert inst.profile.u.vary is False     # a calibration reads fixed


def test_a_slot_may_name_a_declared_parameter(tmp_path):
    text = TCHZ_LINE.sub("TCHZ_Peak_Type(!pku, u0, !pkv, -0.002, !pkw, 0.003, "
                         "!pkx, 0.03, !pky, 0.008, !pkz, 0.0015)", RUN10)
    text = text.replace("iters 0\n", "iters 0\nprm !u0 0.004\n")
    model = _inp(tmp_path, text)
    assert model.tchz[0].values[0] == pytest.approx(0.004)


@pytest.mark.parametrize("value, vary", [
    ("=u0;", None), ("= 2*u0 - 0.004;", None), ("=u0; min 0 max 1", None),
    ("=u0;: 0.004", None), ("=u0;: 5.e-3", None),
    ("=other;: 0.004`_0.0002", True), ("=other;: 4.e-3`_2.e-4", True)])
def test_a_slot_may_be_an_equation_as_topas_writes_one(tmp_path, value, vary):
    """``=expr;`` is how a ``.inp`` ties a slot to a ``prm`` (Technical
    Reference v6 §2.4), so its ``;`` belongs to the value. The number TOPAS
    wrote after it stands where the equation does not resolve, as everywhere in
    this reader. An equation is a constraint and not a refined parameter, so the
    slot's name does not flag it."""
    text = TCHZ_LINE.sub(f"TCHZ_Peak_Type(pku, {value}, !pkv, -0.002, !pkw, 0.003, "
                         "!pkx, 0.03, !pky, 0.008, !pkz, 0.0015)", RUN10)
    text = text.replace("iters 0\n", "iters 0\nprm !u0 0.004_0.0002\n")
    model = _inp(tmp_path, text)
    (call,) = model.tchz
    assert call.values[0] == pytest.approx(0.004)
    assert call.vary[0] is vary
    ref, _ = case_nacl_xray()
    inst = topas.to_instrument(model, ref.fitted_instrument)
    assert inst.profile.u.value == pytest.approx(0.034)


@pytest.mark.parametrize("value", ["=nowhere;", "=0.004; 0.009", "=0.004;: n"])
def test_a_slot_equation_that_is_not_read_whole_is_refused(tmp_path, value):
    model = _with_call(tmp_path, f"TCHZ_Peak_Type(pku, {value}, !pkv, -0.002, !pkw, 0.003, "
                                 "!pkx, 0.03, !pky, 0.008, !pkz, 0.0015)")
    ref, _ = case_nacl_xray()
    with pytest.raises(ValueError, match=re.escape(f"slot 1 value '{value}' does not resolve")):
        topas.to_instrument(model, ref.fitted_instrument)


def test_the_z_fold_is_exact(tmp_path):
    """Z/cos²θ = Z·tan²θ + Z: Γ_G and Γ_L by TOPAS's TCHZ formula and by
    rietx's Caglioti and Lorentzian laws agree across 5-150° 2θ."""
    s = (0.012, -0.007, 0.004, 0.0021, 0.013, 0.0042)
    model = _with_call(tmp_path, "TCHZ_Peak_Type(!a, {}, !b, {}, !c, {}, !d, {}, "
                                 "!e, {}, !f, {})".format(*s))
    ref, _ = case_nacl_xray()
    inst = topas.to_instrument(model, ref.fitted_instrument)
    p = inst.profile
    theta = np.linspace(5.0, 150.0, 2901) / 2.0
    t, c = np.tan(np.radians(theta)), np.cos(np.radians(theta))
    topas_g = np.sqrt(s[0] * t * t + s[1] * t + s[2] + s[3] / (c * c))
    topas_l = s[4] * t + s[5] / c
    rietx_g = gaussian_fwhm(theta, p.u.value, p.v.value, p.w.value)
    rietx_l = lorentzian_fwhm(theta, p.x.value, p.y.value)
    assert np.max(np.abs(rietx_g / topas_g - 1.0)) < 1e-12
    assert np.max(np.abs(rietx_l / topas_l - 1.0)) < 1e-12
    # positive arm: the same values with Z dropped are not the same widths
    dropped = gaussian_fwhm(theta, s[0], s[1], s[2])
    assert np.max(np.abs(dropped / topas_g - 1.0)) > 1e-3


def test_the_secondary_radius_is_read(tmp_path):
    ref, _ = case_nacl_xray()
    model = _inp(tmp_path, RUN10.replace("Rp 217.5 Rs 217.5", "Rp 217.5 Rs 200"))
    assert model.secondary_radii == [200.0]
    inst = topas.to_instrument(model, ref.fitted_instrument)
    assert inst.geometry.goniometer_radius_mm == 200.0
    model = _inp(tmp_path, RUN10.replace("Rp 217.5 Rs 217.5", "Radius(240)"))
    assert model.goniometer_radius_mm == 240.0
    # an equation using Rs is not a statement of it
    assert "/217.5;" in RUN10
    model = _inp(tmp_path, RUN10.replace("Rp 217.5 Rs 217.5", "").replace(
        "/217.5;", "/Rs;"))
    assert model.secondary_radii == [] and model.goniometer_radius_mm is None
    inst = topas.to_instrument(model, ref.fitted_instrument)
    assert (inst.geometry.goniometer_radius_mm
            == ref.fitted_instrument.geometry.goniometer_radius_mm)


@pytest.mark.parametrize("cards, match", [
    ("Rs 200\n  Radius(217.5)", "secondary radius two ways"),
    ("Rs 217.5\n  Radius(217.5, 200)", "secondary radius two ways"),
    ("Radius(rr)", "gives no secondary radius"),
    ("Radius(217.5, rr)", "gives no secondary radius"),
    ("Radius(1, 2, 3)", "gives no secondary radius"),
    ("Rs -5", "not a radius"),
    # an Rs with no value this reader can read is not "no radius stated"
    ("Rp 217.5 Rs rr", "Rs whose value does not resolve"),
])
def test_a_radius_stated_two_ways_or_not_a_radius_is_refused(tmp_path, cards, match):
    ref, _ = case_nacl_xray()
    model = _inp(tmp_path, RUN10.replace("Rp 217.5 Rs 217.5", cards))
    assert model.goniometer_radius_mm is None
    with pytest.raises(ValueError, match=match):
        topas.to_instrument(model, ref.fitted_instrument)


@pytest.mark.parametrize("cards, radii", [
    ("Rp 217.5 Rs\n    200", [200.0]),                 # a line break is space
    ("Radius(200.)", [200.0]),
    ("Radius(2 * 100)", [200.0]),
    # Radius(rp, rs): the second is Rs, as TOPAS 6 divides by it (issue #1650:
    # 200.00 and 100.00 mm read off the peak shifts of these two calls)
    ("Radius(100, 200)", [200.0]),
    ("Radius(200, 100)", [100.0]),
    ("Rs 200\n  Radius(217.5, 200)", [200.0, 200.0]),
    ("Radius(= nowhere;, 200)", [200.0]),               # as `Rp` unread beside `Rs`
    # an equation using Rs, with a term after it, states nothing
    ("Rs 200\n  th2_offset = -2*Rad*(0.05)*Cos(Th)/Rs -0.002;", [200.0]),
])
def test_the_secondary_radius_spellings(tmp_path, cards, radii):
    model = _inp(tmp_path, RUN10.replace("Rp 217.5 Rs 217.5", cards))
    assert model.secondary_radii == radii
    assert model.goniometer_radius_mm == radii[0]


@pytest.mark.parametrize("call, match", [
    ("TCHZ_Peak_Type(!a, 0.004, !b, -0.002, !c, 0.003, !d, 0.03, !e, 0.008)",
     "10 arguments"),
    ("TCHZ_Peak_Type(!a, 0.004, !b, -0.002, !c, 0.003, !d, -0.01, !e, 0.008, "
     "!f, 0.0015)", "W = slot 3 \\+ slot 4"),
    ("TCHZ_Peak_Type(!a, 0.004, !b, -0.002, !c, 0.003, !d, 0.0, !e, 0.008, "
     "!f, -0.001)", "X = slot 6"),
    ("TCHZ_Peak_Type(!a, 0.004, !b, -0.002, !c, 0.003, !d, 0.0, !e, -0.05, "
     "!f, 0.001)", "negative above 2θ"),
    ("TCHZ_Peak_Type(!a, 0.0, !b, -0.05, !c, 0.001, !d, 0.0, !e, 0.008, "
     "!f, 0.001)", "Gaussian FWHM².*negative above 2θ = 2\\.292°.*Refine the"),
    ("TCHZ_Peak_Type(!a, -0.001, !b, 0.0, !c, 0.01, !d, 0.0, !e, 0.008, "
     "!f, 0.001)", "Gaussian FWHM².*negative above 2θ = 144\\.903°"),
    ("TCHZ_Peak_Type(!a, 0.004, !b, -0.002, !c, 0.003, !d, 0.0, !e, nope, "
     "!f, 0.001)", "slot 5 value 'nope'"),
    ("TCHZ_Peak_Type(!a, 1e999, !b, -0.002, !c, 0.003, !d, 0.0, !e, 0.008, "
     "!f, 0.001)", "slot 1 value '1e999' does not resolve to a finite"),
])
def test_a_profile_this_package_cannot_hold_is_refused(tmp_path, call, match):
    model = _with_call(tmp_path, call)
    # the structure import does not depend on the profile
    assert topas.to_structure(model).phases[0].name == "NaCl"
    ref, _ = case_nacl_xray()
    with pytest.raises(ValueError, match=match) as info:
        topas.to_instrument(model, ref.fitted_instrument)
    assert "case.inp" in str(info.value)


@pytest.mark.parametrize("call, measured", [
    # W below zero, and a variance that goes negative through V
    ("TCHZ_Peak_Type(!a, 0.004, !b, -0.002, !c, 0.003, !d, -0.01, !e, 0.008, "
     "!f, 0.0015)", True),
    ("TCHZ_Peak_Type(!a, 0.0, !b, -0.05, !c, 0.001, !d, 0.0, !e, 0.008, "
     "!f, 0.001)", True),
    # X below zero is still not measured
    ("TCHZ_Peak_Type(!a, 0.004, !b, -0.002, !c, 0.003, !d, 0.0, !e, 0.008, "
     "!f, -0.001)", False),
])
def test_the_refusal_says_what_was_measured_about_a_negative_variance(
        tmp_path, call, measured):
    """TOPAS 6 takes the absolute value of a negative Gaussian variance
    (three zero-cycle runs, issue #1650) and `ProfileTCHZ` has no such term,
    so the widths would be wrong: that is the reason, and the refusal stays.
    A negative X is a different term and keeps "not measured"."""
    model = _with_call(tmp_path, call)
    ref, _ = case_nacl_xray()
    with pytest.raises(ValueError) as info:
        topas.to_instrument(model, ref.fitted_instrument)
    message = str(info.value)
    if measured:
        assert "takes the absolute value of a negative Gaussian variance" in message
        assert "ProfileTCHZ has no such term" in message
        assert "not measured" not in message
    else:
        assert "negative X is not measured" in message
        assert "absolute value" not in message


@pytest.mark.parametrize("cards, read", [
    ("start_X 10\n finish_X 140", True), ("finish_X = 100 + 40;", True),
    ("start_X 10\n finish_X 150", False), ("start_X 10", False),
    ("finish_X nope", False), ("", False)])
def test_a_width_is_judged_in_the_range_the_file_fits(tmp_path, cards, read):
    """The dataset's ``start_X`` and ``finish_X``. A file stating no end is
    judged to 180° (WP-2326)."""
    call = ("TCHZ_Peak_Type(!a, -0.001, !b, 0.0, !c, 0.01, !d, 0.0, !e, 0.008, "
            "!f, 0.001)")      # negative above 144.903°
    model = _with_call(tmp_path, f"{cards}\n  {call}")
    ref, _ = case_nacl_xray()
    if not read:
        with pytest.raises(ValueError, match=r"negative above 2θ = 144\.903°"):
            topas.to_instrument(model, ref.fitted_instrument)
        return
    found = []
    out = topas.to_instrument(model, ref.fitted_instrument, diagnostics=found)
    assert out.profile.u.value == -0.001
    (d,) = [d for d in found if "negative" in d.message]
    assert (d.level, d.code) == ("info", "TOPAS_PROFILE_ADJUSTED")
    assert "above 2θ = 144.903°" in d.message and "140° the file fits" in d.message


def test_a_gaussian_variance_that_is_negative_only_to_rounding_is_read(tmp_path):
    """The positive arm of the V and U check: a coefficient a part in 1e9 of
    the largest is rounding, so slots that cancel to it do not refuse a file,
    and run 10's own V < 0 (its discriminant is negative) reads."""
    ref, _ = case_nacl_xray()
    model = _with_call(tmp_path, "TCHZ_Peak_Type(!a, -1e-20, !b, 0.0, !c, 0.01, "
                                 "!d, 0.0, !e, 0.008, !f, 0.001)")
    assert topas.to_instrument(model, ref.fitted_instrument).profile.w.value == 0.01
    _, inst = _read(10)
    assert inst.profile.v.value < 0.0


def test_no_call_is_refused(tmp_path):
    model = _with_call(tmp_path, "peak_type pv")
    ref, _ = case_nacl_xray()
    with pytest.raises(ValueError, match="states no TCHZ_Peak_Type"):
        topas.to_instrument(model, ref.fitted_instrument)


def test_a_phase_the_file_does_not_name_is_chosen_by_its_made_name(tmp_path):
    second = RUN10[RUN10.index("str\n"):].replace(
        "!pkx, 0.03", "!pkx, 0.02")
    second = re.sub(r'phase_name\s+"NaCl"', "", second)
    model = _inp(tmp_path, RUN10.replace("Out_X_Ycalc", "' Out_X_Ycalc") + second)
    assert [c.phase for c in model.tchz] == ["NaCl", "phase 2"]
    ref, _ = case_nacl_xray()
    inst = topas.to_instrument(model, ref.fitted_instrument, phase="phase 2")
    assert inst.profile.u.value == pytest.approx(0.004 + 0.02)


def test_two_phases_stating_two_profiles_need_a_choice(tmp_path):
    second = RUN10[RUN10.index("str\n"):].replace('"NaCl"', '"KCl"').replace(
        "!pkx, 0.03", "!pkx, 0.02")
    text = RUN10.replace("Out_X_Ycalc", "' Out_X_Ycalc") + second
    model = _inp(tmp_path, text)
    assert [c.phase for c in model.tchz] == ["NaCl", "KCl"]
    ref, _ = case_nacl_xray()
    with pytest.raises(ValueError, match="2 different profiles .*phase="):
        topas.to_instrument(model, ref.fitted_instrument)
    inst = topas.to_instrument(model, ref.fitted_instrument, phase="KCl")
    assert inst.profile.u.value == pytest.approx(0.004 + 0.02)
    with pytest.raises(ValueError, match="phase='LiF' names no phase"):
        topas.to_instrument(model, ref.fitted_instrument, phase="LiF")


def test_a_dataset_level_call_applies_to_every_phase(tmp_path):
    call = TCHZ_LINE.search(RUN10).group(0)
    text = RUN10.replace(f"  {call}\n", "").replace(
        "  convolution_step 3\n", f"  convolution_step 3\n  {call}\n")
    model = _inp(tmp_path, text)
    assert [c.phase for c in model.tchz] == [""]
    ref, _ = case_nacl_xray()
    inst = topas.to_instrument(model, ref.fitted_instrument, phase="NaCl")
    assert inst.profile.w.value == pytest.approx(0.033)


def test_each_profile_entry_names_its_topas_and_gsas2_equivalent():
    """The help entries carry the translation a session otherwise reads the
    source for: the TCHZ slot by position, the GSAS-II letter, and on U and W
    how TOPAS's Z folds in."""
    from rietx.help import PARAMETER_HELP

    slots = dict(u="first", v="second", w="third", x="sixth", y="fifth")
    for name, slot in slots.items():
        text = PARAMETER_HELP[f"instrument.profile.{name}"].description
        assert f"{slot} value of `TCHZ_Peak_Type`" in text, name
        assert f"In GSAS-II it is `{name.upper()}`" in text, name
    for name in ("u", "w"):
        assert "Z/cos²θ" in PARAMETER_HELP[f"instrument.profile.{name}"].description
    # the slots the entries name are the ones the reader maps
    for name, slot in slots.items():
        index = ["first", "second", "third", "fourth", "fifth", "sixth"].index(slot)
        assert name in topas.TCHZ_SLOT_TERMS[index]


def test_a_call_in_a_pawley_phase_is_that_phase_s(tmp_path):
    """An ``hkl_Is`` phase is a phase too: its call is selectable by its
    name, and is not a dataset-level call applying to every phase."""
    call = TCHZ_LINE.search(RUN10).group(0)
    pawley = ('hkl_Is\n  phase_name "LiF"\n  space_group "F m -3 m"\n'
              '  a 4.03 b 4.03 c 4.03 al 90 be 90 ga 90\n  '
              + call.replace("0.03", "0.02") + "\n")
    model = _inp(tmp_path, RUN10 + pawley)
    assert [c.phase for c in model.tchz] == ["NaCl", "LiF"]
    assert [c.dataset for c in model.tchz] == [0, 0]
    ref, _ = case_nacl_xray()
    inst = topas.to_instrument(model, ref.fitted_instrument, phase="LiF")
    assert inst.profile.u.value == pytest.approx(0.024)


def test_a_phase_call_against_a_dataset_level_one_is_refused(tmp_path):
    call = TCHZ_LINE.search(RUN10).group(0)
    text = RUN10.replace("  convolution_step 3\n", "  convolution_step 3\n  "
                         + call.replace("0.03", "0.02") + "\n")
    model = _inp(tmp_path, text)
    ref, _ = case_nacl_xray()
    with pytest.raises(ValueError, match="The call in phase 'NaCl' and a dataset-level"):
        topas.to_instrument(model, ref.fitted_instrument, phase="NaCl")


def test_the_caller_box_opens_no_further_than_the_value(tmp_path):
    """A caller's own box narrower than the file's value widens to take it;
    W and X never open past their floors, and the caller's copy is untouched."""
    model = _with_call(tmp_path, "TCHZ_Peak_Type(!a, 0.004, !b, 0.002, !c, 0.0, "
                                 "!d, 0.0, !e, 0.008, !f, 0.0)")
    ref, _ = case_nacl_xray()
    base = ref.fitted_instrument.model_copy(deep=True)
    base.profile.x.value = 0.01
    base.profile.x.min = 0.002
    base.profile.w.value = 0.01
    base.profile.w.min = 0.005
    inst = topas.to_instrument(model, base)
    assert inst.profile.x.min == 0.0 and inst.profile.x.value == 0.0
    assert inst.profile.w.min == inst.profile.w.value > 0.0
    assert base.profile.x.min == 0.002 and base.profile.x.value == 0.01


def test_each_adjustment_is_reported_on_the_channel(tmp_path):
    """W raised to the Γ_G² floor and a min/max box widened each come back as
    one ``TOPAS_PROFILE_ADJUSTED`` per parameter moved, naming the file's
    value; a read that moves nothing reports nothing, and the list changes
    nothing about the instrument returned."""
    model = _with_call(tmp_path, "TCHZ_Peak_Type(!a, 0.004, !b, 0.002, !c, 0.0, "
                                 "!d, 0.0, !e, 0.008, !f, 0.0)")
    ref, _ = case_nacl_xray()
    base = ref.fitted_instrument.model_copy(deep=True)
    base.profile.x.value = 0.01
    base.profile.x.min = 0.002
    base.profile.w.value = 0.01
    base.profile.w.min = 0.005
    base.profile.u.value = 0.0
    base.profile.u.max = 0.001
    found = []
    inst = topas.to_instrument(model, base, diagnostics=found)
    by_path = {d.where[0]: d for d in found}
    assert set(by_path) == {"instrument.profile.u", "instrument.profile.w",
                            "instrument.profile.x"}
    assert {(d.level, d.code) for d in found} == {("info", "TOPAS_PROFILE_ADJUSTED")}
    w = by_path["instrument.profile.w"].message
    assert "W = 0," in w and "raised to 1e-08" in w and "min 0.005" in w
    assert "max 0.001" in by_path["instrument.profile.u"].message
    assert "min 0.002" in by_path["instrument.profile.x"].message
    assert topas.to_instrument(model, base).model_dump() == inst.model_dump()

    quiet = []
    topas.to_instrument(topas.read_topas_inp(DATA / "topas_tchz_nacl_xray_run10.inp"),
                        ref.fitted_instrument, diagnostics=quiet)
    assert quiet == []


def _dataset_level(text):
    """``text`` with run 10's call moved from the phase to the dataset."""
    call = TCHZ_LINE.search(RUN10).group(0)
    return text.replace(f"  {call}\n", "").replace(
        "  convolution_step 3\n", f"  convolution_step 3\n  {call}\n")


def _second_dataset(radius="Rs 240", call=None):
    call = call or TCHZ_LINE.search(RUN10).group(0).replace("0.03", "0.02")
    return f'xdd "b.xye" xye_format\n  {radius}\n  {call}\n'


def test_two_datasets_are_chosen_by_dataset_not_phase(tmp_path):
    """Two ``xdd`` blocks, each with its own dataset-level call and radius
    (review of #1646): the refusal names the datasets and ``dataset=``, and
    ``dataset=`` or a phase of one dataset reads that dataset's profile and
    radius. ``phase=`` was the only advice, and it could not help."""
    model = _inp(tmp_path, _dataset_level(RUN10) + _second_dataset())
    assert [(c.phase, c.dataset) for c in model.tchz] == [("", 0), ("", 1)]
    assert model.secondary_radii == [217.5, 240.0]
    assert model.secondary_radius_datasets == [0, 1]
    ref, _ = case_nacl_xray()
    with pytest.raises(ValueError, match="datasets 0, 1.*pass dataset=") as info:
        topas.to_instrument(model, ref.fitted_instrument)
    assert "phase=" not in str(info.value)
    for kw, u, radius in ((dict(dataset=0), 0.034, 217.5),
                          (dict(phase="NaCl"), 0.034, 217.5),
                          (dict(dataset=1), 0.024, 240.0)):
        inst = topas.to_instrument(model, ref.fitted_instrument, **kw)
        assert inst.profile.u.value == pytest.approx(u), kw
        assert inst.geometry.goniometer_radius_mm == radius, kw
    with pytest.raises(ValueError, match="opens 2 dataset"):
        topas.to_instrument(model, ref.fitted_instrument, dataset=2)
    with pytest.raises(ValueError, match="'NaCl' sits in dataset"):
        topas.to_instrument(model, ref.fitted_instrument, phase="NaCl", dataset=1)


def test_two_datasets_radii_are_not_one_radius_stated_two_ways(tmp_path):
    """One profile, and a radius per dataset: the refusal says so and names
    both ways past it, rather than "states the secondary radius two ways"."""
    call = TCHZ_LINE.search(RUN10).group(0)
    model = _inp(tmp_path, _dataset_level(RUN10) + _second_dataset(call=call))
    ref, _ = case_nacl_xray()
    with pytest.raises(ValueError, match="different secondary radius in datasets "
                                         "0, 1 .*dataset=.*radius_mm="):
        topas.to_instrument(model, ref.fitted_instrument)
    inst = topas.to_instrument(model, ref.fitted_instrument, dataset=1)
    assert inst.geometry.goniometer_radius_mm == 240.0


def test_a_phase_that_names_no_phase_is_refused(tmp_path):
    """With only a dataset-level call, a ``phase=`` naming no phase returned
    that call's profile without complaint (review of #1646). A Pawley phase
    with no call of its own is still a phase."""
    pawley = ('hkl_Is\n  phase_name "LiF"\n  space_group "F m -3 m"\n'
              '  a 4.03 b 4.03 c 4.03 al 90 be 90 ga 90\n')
    model = _inp(tmp_path, _dataset_level(RUN10) + pawley)
    assert model.phase_datasets == {"NaCl": (0,), "LiF": (0,)}
    ref, _ = case_nacl_xray()
    with pytest.raises(ValueError, match="phase='NoSuchPhase' names no phase "
                                         "of the file .*'NaCl', 'LiF'"):
        topas.to_instrument(model, ref.fitted_instrument, phase="NoSuchPhase")
    inst = topas.to_instrument(model, ref.fitted_instrument, phase="LiF")
    assert inst.profile.u.value == pytest.approx(0.034)


def test_a_displacement_divides_by_the_second_radius(tmp_path):
    """The shift of a displaced specimen is −2·s·cosθ/Rs (Technical Reference
    § 8, the ``th2_offset`` entry), so the instrument read from
    ``Radius(100, 200)`` shifts its peaks half as far as ``Radius(200, 100)``'s."""
    ref, _ = case_nacl_xray()
    shifts = []
    for call in ("Radius(100, 200)", "Radius(200, 100)"):
        inst = topas.to_instrument(
            _inp(tmp_path, RUN10.replace("Rp 217.5 Rs 217.5", call)),
            ref.fitted_instrument)
        inst.geometry.sample_displacement.value = 0.1
        inst.zero_shift.value = 0.0
        rows = rx.Refinement(ref.fitted_structure, inst, history=False
                             ).reflection_table(two_theta_limits=(20.0, 60.0))
        shifts.append([r.two_theta for r in rows])
        inst.geometry.sample_displacement.value = 0.0
        rows = rx.Refinement(ref.fitted_structure, inst, history=False
                             ).reflection_table(two_theta_limits=(20.0, 60.0))
        shifts[-1] = np.subtract(shifts[-1], [r.two_theta for r in rows])
    assert shifts[1] == pytest.approx(2.0 * shifts[0], rel=1e-6)
    assert np.all(shifts[0] < 0.0)


@pytest.mark.parametrize("cards", ["Radius(217.5, rr)", "Rs 200\n  Radius(217.5)"])
def test_radius_mm_reads_the_profile_past_a_radius_refusal(tmp_path, cards):
    """A radius this reader refuses blocked the whole profile, and the advice
    to set the radius on the instrument could not be followed: there was no
    instrument (review of #1646). The refusal names ``radius_mm=``, and that
    reads the profile with the caller's radius."""
    model = _inp(tmp_path, RUN10.replace("Rp 217.5 Rs 217.5", cards))
    ref, _ = case_nacl_xray()
    with pytest.raises(ValueError, match="Pass radius_mm="):
        topas.to_instrument(model, ref.fitted_instrument)
    inst = topas.to_instrument(model, ref.fitted_instrument, radius_mm=200)
    assert inst.geometry.goniometer_radius_mm == 200.0
    assert inst.profile.u.value == pytest.approx(0.034)
    with pytest.raises(ValueError, match="radius_mm=-1 is not a radius"):
        topas.to_instrument(model, ref.fitted_instrument, radius_mm=-1)


def _without_calls(text):
    return TCHZ_LINE.sub("", text)


def test_a_call_stated_in_some_datasets_only_is_refused(tmp_path):
    """Two datasets of which only the second states the call (review of #1646,
    round 2): the second's profile came back with no word that the first
    states none. Both refuse, naming the datasets and ``dataset=``; a chosen
    dataset reads as it did, and so does a file where each states its own."""
    call = TCHZ_LINE.search(RUN10).group(0)
    model = _inp(tmp_path, _without_calls(RUN10) + _second_dataset(call=call))
    assert [(c.phase, c.dataset) for c in model.tchz] == [("", 1)]
    ref, _ = case_nacl_xray()
    with pytest.raises(ValueError, match=r"dataset\(s\) 1 state a TCHZ_Peak_Type.*"
                                         r"dataset\(s\) 0 state none.*dataset="):
        topas.to_instrument(model, ref.fitted_instrument)
    inst = topas.to_instrument(model, ref.fitted_instrument, dataset=1)
    assert inst.geometry.goniometer_radius_mm == 240.0


def test_a_profile_and_a_radius_from_two_datasets_are_not_one_instrument(tmp_path):
    """The first dataset states the only ``Rs`` and the second the only call:
    no dataset states the instrument that came back."""
    call = TCHZ_LINE.search(RUN10).group(0)
    text = (_without_calls(RUN10).replace("Rp 217.5 Rs 217.5", "Rs 180")
            + _second_dataset(radius="", call=call))
    model = _inp(tmp_path, text)
    assert model.secondary_radii == [180.0]
    ref, _ = case_nacl_xray()
    with pytest.raises(ValueError, match=r"dataset\(s\) 0 state none"):
        topas.to_instrument(model, ref.fitted_instrument)


def test_a_radius_stated_in_some_datasets_only_is_refused(tmp_path):
    """One profile in both datasets, and only the first states ``Rs``."""
    call = TCHZ_LINE.search(RUN10).group(0)
    model = _inp(tmp_path, _dataset_level(RUN10) + _second_dataset(radius="", call=call))
    assert model.secondary_radius_datasets == [0]
    ref, _ = case_nacl_xray()
    with pytest.raises(ValueError, match=r"radius in dataset\(s\) 0 and none in "
                                         r"dataset\(s\) 1.*dataset=.*radius_mm="):
        topas.to_instrument(model, ref.fitted_instrument)
    assert topas.to_instrument(model, ref.fitted_instrument, dataset=0
                               ).geometry.goniometer_radius_mm == 217.5
    assert topas.to_instrument(model, ref.fitted_instrument, radius_mm=200
                               ).geometry.goniometer_radius_mm == 200.0


def test_a_file_stating_the_same_instrument_everywhere_reads_without_a_keyword(tmp_path):
    """The positive arm of the three refusals above: two datasets that state
    the same call and the same radius, and two phases that state the same
    call, are one instrument and read with neither ``dataset=`` nor
    ``phase=``."""
    call = TCHZ_LINE.search(RUN10).group(0)
    ref, _ = case_nacl_xray()
    model = _inp(tmp_path, _dataset_level(RUN10)
                 + _second_dataset(radius="Rs 217.5", call=call))
    inst = topas.to_instrument(model, ref.fitted_instrument)
    assert inst.profile.u.value == pytest.approx(0.034)
    assert inst.geometry.goniometer_radius_mm == 217.5
    second = RUN10[RUN10.index("str\n"):].replace('"NaCl"', '"KCl"')
    model = _inp(tmp_path, RUN10.replace("Out_X_Ycalc", "' Out_X_Ycalc") + second)
    assert [c.phase for c in model.tchz] == ["NaCl", "KCl"]
    assert topas.to_instrument(model, ref.fitted_instrument
                               ).profile.u.value == pytest.approx(0.034)


@pytest.mark.parametrize("tail", [
    # the call after the Pawley block, and before it, in one phase's own cards
    'phase_name "H"\n  space_group "F m -3 m"\n  a 5.6\n  hkl_Is\n'
    '    hkl_m_d_th2 1 1 1 8 3.2 27.\n  {call}\n',
    'phase_name "H"\n  space_group "F m -3 m"\n  a 5.6\n  {call}\n  hkl_Is\n'
    '    hkl_m_d_th2 1 1 1 8 3.2 27.\n',
    'phase_name "X"\n  xo_Is\n    xo 27.0 I 100\n  {call}\n',
])
def test_one_phase_with_a_pawley_block_reads_without_a_keyword(tmp_path, tail):
    """The block ``hkl_Is`` or ``xo_Is`` opens inside one ``str`` is the same
    phase, so a file of one such phase is one instrument: the phase-level
    refusal must not count the block as a second, silent phase."""
    call = TCHZ_LINE.search(RUN10).group(0)
    model = _inp(tmp_path, RUN10[:RUN10.index("str\n")] + "str\n  "
                 + tail.format(call=call))
    ref, _ = case_nacl_xray()
    inst = topas.to_instrument(model, ref.fitted_instrument)
    assert inst.profile.u.value == pytest.approx(0.034)


def test_a_fold_that_cancels_to_rounding_is_not_a_negative_w(tmp_path):
    """Slots 3 and 4 fold into W, and 0.3 + (-0.1 - 0.2) is -5.6e-17: rounding,
    the same part in 1e9 that the Gaussian check forgives."""
    call = ("TCHZ_Peak_Type(!a, 0.5, !b, 0.002, !c, 0.3, !d, -0.1, !e, 0.008, "
            "!f, 0.0)").replace("!d, -0.1", "!d, -0.30000000000000004")
    model = _with_call(tmp_path, call)
    ref, _ = case_nacl_xray()
    inst = topas.to_instrument(model, ref.fitted_instrument)
    assert inst.profile.w.value >= 0.0


def test_a_call_stated_in_some_phases_only_is_refused(tmp_path):
    """One dataset, phase A stating the call and phase B another peak shape:
    A's profile came back for both. ``phase=`` reads A's, as it did."""
    second = RUN10[RUN10.index("str\n"):].replace('"NaCl"', '"KCl"')
    second = TCHZ_LINE.sub("PV_Peak_Type(!pkh, 0.1, !pkm, 0.5)", second)
    model = _inp(tmp_path, RUN10.replace("Out_X_Ycalc", "' Out_X_Ycalc") + second)
    assert [c.phase for c in model.tchz] == ["NaCl"]
    ref, _ = case_nacl_xray()
    with pytest.raises(ValueError, match=r"phase\(s\) 'NaCl' state a TCHZ_Peak_Type.*"
                                         r"phase\(s\) 'KCl' state none.*phase="):
        topas.to_instrument(model, ref.fitted_instrument)
    inst = topas.to_instrument(model, ref.fitted_instrument, phase="NaCl")
    assert inst.profile.u.value == pytest.approx(0.034)


@pytest.mark.parametrize("card, k", [
    ("LP_Factor(90)", 1.0), ("LP_Factor(!mono, 26.4)", 0.5548), ("", 0.7)])
def test_the_files_polarisation_comes_with_its_profile(tmp_path, card, k):
    """The caller's K stays where the file states none (WP-1911)."""
    text = re.sub(r"\bLP_Factor\([^)]*\)", card, RUN10)
    given = rx.Instrument.bragg_brentano()
    given.source.polarization.value = 0.7
    given.source.polarization.vary = True
    made = topas.to_instrument(_inp(tmp_path, text), given).source.polarization
    assert made.value == pytest.approx(k, abs=5e-5)
    assert made.vary is (True if not card else False)
    assert given.source.polarization.value == 0.7


def test_a_polarisation_that_gives_no_angle_keeps_the_callers(tmp_path):
    text = re.sub(r"\bLP_Factor\([^)]*\)", "LP_Factor(unset_name)", RUN10)
    notes = []
    made = topas.to_instrument(_inp(tmp_path, text), rx.Instrument.bragg_brentano(),
                               diagnostics=notes)
    assert made.source.polarization.value == 0.5
    [note] = [d for d in notes if d.where == ["instrument.polarization"]]
    assert note.level == "warning" and "LP_Factor(unset_name)" in note.message


#: Run 10's emission profile, as the writer states it.
LINES = """  lam ymin_on_ymax 1e-06
    la 1.0 lo 1.5405929 lh 1e-06
    la 0.5 lo 1.5444274 lh 1e-06
"""


def _lines(instrument):
    return [(ln.wavelength.value, ln.weight.value) for ln in instrument.source.lines]


@pytest.mark.parametrize("run", [10, 11])
def test_the_source_is_the_files_own(run):
    """A Mo tube passed in, and TOPAS's own Cu pattern comes out: the ``la`` and
    ``lo`` lines and ``LP_Factor`` make the source (issue #1650)."""
    ref, _ = case_nacl_xray()
    passed = ref.fitted_instrument.model_copy(deep=True)
    passed.source = rx.Instrument.bragg_brentano(radiation="MoKa").source
    passed.source.polarization.value = 0.9
    model = topas.read_topas_inp(DATA / f"topas_tchz_nacl_xray_run{run}.inp")
    inst = topas.to_instrument(model, passed)
    assert _lines(inst) == [(1.5405929, 1.0), (1.5444274, 0.5)]
    assert inst.source.polarization.value == 0.5
    assert not any(p.vary for ln in inst.source.lines for p in (ln.wavelength, ln.weight))
    # each wavelength keeps the unit and the floor an instrument's own has
    assert {(ln.wavelength.unit, ln.wavelength.min) for ln in inst.source.lines} == {
        (ln.wavelength.unit, ln.wavelength.min) for ln in passed.source.lines}
    assert _oracle(run, inst) < ORACLE_TOL          # measured 2.1e-3 and 2.5e-3
    assert _lines(passed)[0][0] == 0.70931715       # the one passed in is unchanged
    # positive arm: the passed source under the file's widths is another pattern
    arm = inst.model_copy(deep=True)
    arm.source = passed.source
    assert _oracle(run, arm) > 0.5


def test_the_reference_line_comes_first_and_its_area_goes_to_the_scale(tmp_path):
    """TOPAS's pattern is linear in every ``la`` (issue #1650), and rietx's first
    line has weight 1. So the same pattern stated with the areas 0.4 and 0.8 at
    a scale 1.25 times larger, weaker line first, is one source and one scale."""
    other = """  lam ymin_on_ymax 1e-06
    la 0.4 lo 1.5444274 lh 1e-06
    la 0.8 lo 1.5405929 lh 1e-06
"""
    ref, _ = case_nacl_xray()
    a, b = (_inp(tmp_path, text) for text in (RUN10, RUN10.replace(LINES, other).replace(
        "scale ! 5e-05", "scale ! 6.25e-05")))
    assert _lines(topas.to_instrument(b, ref.fitted_instrument)) == _lines(
        topas.to_instrument(a, ref.fitted_instrument))
    s, t = (topas.to_structure(m, scale="rietx").phases[0].scale.value for m in (a, b))
    assert t == pytest.approx(s, rel=1e-12)
    assert topas.to_structure(b).phases[0].scale.value == 6.25e-05


@pytest.mark.parametrize("profile", [
    "  CuKa5(0.0001)\n",
    "  CuKa4_Holzer(0.0001)\n",
    LINES.replace("lo 1.5444274", "lo nowhere"),
    LINES.replace("la 0.5", "la nowhere"),
    LINES + "  CuKa5(0.0001)\n",                       # two profiles
    LINES + LINES.replace("1.5405929", "1.5406"),
    "",
])
def test_the_passed_lines_stay_where_the_file_gives_none(tmp_path, profile):
    ref, _ = case_nacl_xray()
    passed = ref.fitted_instrument.model_copy(deep=True)
    passed.source = rx.Instrument.bragg_brentano(radiation="MoKa").source
    model = _inp(tmp_path, RUN10.replace(LINES, profile))
    assert _lines(topas.to_instrument(model, passed)) == _lines(passed)
    assert topas.to_structure(model, scale="rietx").phases[0].scale.value == 1e-4


@pytest.mark.parametrize("card", [
    "  lam ymin_on_ymax 1e-06 no_th_dependence\n    la 1 lo 0.02 lh 1\n",
    # the standard macro, before the lines and after them
    "  No_Th_Dependence\n    la 1 lo 0.02 lh 1\n",
    "  lam ymin_on_ymax 1e-06\n    la 1 lo 0.02 lh 1\n  No_Th_Dependence\n",
])
def test_an_angle_is_no_wavelength(tmp_path, card):
    """Under ``no_th_dependence`` TOPAS draws a line ``lo`` degrees from its
    peak (issue #1650), so 0.02 there is no wavelength."""
    model = _inp(tmp_path, RUN10.replace(LINES, card))
    assert model.wavelength is None
    assert model.emission_lines[0].wavelength == 0.02   # as the file states it
    ref, _ = case_nacl_xray()
    assert _lines(topas.to_instrument(model, ref.fitted_instrument)) == _lines(
        ref.fitted_instrument)


def test_a_neutron_wavelength_is_the_files(tmp_path):
    text = RUN10.replace(LINES, "  lam ymin_on_ymax 1e-06\n    la 2 lo 2.41 lh 1e-06\n"
                         ).replace("LP_Factor(0)", "LP_Factor(90)\n  neutron_data")
    model = _inp(tmp_path, text)
    neutron = topas.to_instrument(model, rx.Instrument.constant_wavelength_neutron(1.5))
    assert neutron.source.wavelength.value == 2.41 and not neutron.source.wavelength.vary
    # a bound of the passed instrument that has to move is said
    boxed, notes = rx.Instrument.constant_wavelength_neutron(1.5), []
    boxed.source.wavelength.max = 1.6
    made = topas.to_instrument(model, boxed, diagnostics=notes)
    assert made.source.wavelength.value == 2.41 < made.source.wavelength.max
    assert [(d.code, d.where) for d in notes] == [
        ("TOPAS_PROFILE_ADJUSTED", ["instrument.source.wavelength"])]
    # another radiation's instrument keeps its own source
    xray = rx.Instrument.bragg_brentano(radiation="MoKa")
    assert _lines(topas.to_instrument(model, xray)) == _lines(xray)
    assert topas.to_structure(model, scale="rietx").phases[0].scale.value == pytest.approx(
        5e-05 / 100 * 2)


def test_each_dataset_gives_its_own_source(tmp_path):
    """Two patterns of one file at two wavelengths, and the scale of each."""
    call = TCHZ_LINE.search(RUN10).group(0)
    second = _second_dataset(call=call)
    mo = ("  lam ymin_on_ymax 1e-06\n    la 0.8 lo 0.7093 lh 1e-06\n  LP_Factor(0)\n")
    head, sep, rest = second.partition("\n")
    model = _inp(tmp_path, RUN10 + head + sep + mo + rest)
    ref, _ = case_nacl_xray()
    assert [_lines(topas.to_instrument(model, ref.fitted_instrument, dataset=d))[0]
            for d in (0, 1)] == [(1.5405929, 1.0), (0.7093, 1.0)]
