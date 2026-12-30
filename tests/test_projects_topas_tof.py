"""Time-of-flight datasets in a TOPAS ``.inp`` (``io/projects/topas_tof.py``).

Every fixture is written inline from the Technical Reference's grammar and the
laws measured against TOPAS v6 (``tests/data/README.md`` § TOPAS time of
flight); no archive file and no archive number is used. Each law test states
the measurement it pins, so a change that breaks one names which.
"""

import math
import re
from pathlib import Path

import numpy as np
import pytest

from rietx.io.projects import topas_tof as TT
from rietx.io.projects.topas import TopasInpError, read_topas_inp, to_structure
from rietx.model.profiles.pseudovoigt import tch_gamma_eta
from rietx.schemas import Parameter
from rietx.schemas.instrument import (
    BackgroundChebyshev,
    IncidentSpectrum,
    Instrument,
    ProfileTOF,
)
from rietx.schemas.structure import Atom, Cell, Phase, Structure

LN1000 = math.log(1000.0)


def _inp(directory: Path, text: str, name: str = "tof.inp") -> Path:
    path = directory / name
    path.write_text(text, encoding="utf-8")
    return path


#: One phase, written the way `str` blocks are; its profile lines are added
#: per test, so what reads is attributable to the line that was added.
_PHASE = ('  str\n    phase_name "P"\n    space_group "P m -3 m"\n'
          '    a 4.0 b 4.0 c 4.0 al 90 be 90 ga 90\n    scale @ 0.001\n'
          '    site A1 x 0 y 0 z 0 occ Ni 1 beq 0.5\n')
_HEAD = ('xdd "bank.xye"\n  neutron_data\n  TOF_LAM(0.001)\n'
         '  start_X 5000 finish_X 30000\n'
         '  TOF_x_axis_calibration(!t0, 7.5, t1, 10000, !t2, -3.25)\n'
         '  scale_pks = D_spacing^4;\n')
#: A whole representable shape: TOF_PV for the widths, one TOF_Exponential
#: per side in the two laws rietx's α and β follow.
_SHAPE = ('    TOF_PV(@, 50, @, 0.3, t1)\n'
          '    TOF_Exponential(!a0, 20, !a1, 4, 1, t1, -)\n'
          '    TOF_Exponential(!b0, 2, !b1, 0.5, 4, t1, +)\n')


def _bank(tmp_path, head=_HEAD, phase=_PHASE + _SHAPE):
    model = read_topas_inp(_inp(tmp_path, head + phase))
    return model, model.tof_banks[0]


# ------------------------------------------------------------ the equations

@pytest.mark.parametrize("expr, value", [
    ("6 / 2 3", 9.0),            # juxtaposition is `*`, same rank, left to right
    ("8 / 2 Sqrt(4)", 8.0),
    ("2 ^ 3 2", 16.0),           # `^` binds tighter than juxtaposition
    ("2 3 ^ 2", 18.0),
    ("-2^2", -4.0),              # unary minus below `^`
    ("2^3^2", 512.0),            # `^` is right-associative
    ("12 / 2 / 3", 2.0),
    ("2 (3 + 1)", 8.0),
    ("-Ln(0.001) / 2", LN1000 / 2),
])
def test_an_equation_evaluates_as_topas_evaluates_it(expr, value):
    """Each value is TOPAS v6's own `: value` write-back for the same text."""
    law, why = TT._law(expr, {})
    assert why is None and law(1.0) == pytest.approx(value, rel=1e-14)


def test_an_unknown_name_is_unreadable_rather_than_zero():
    law, why = TT._law("a + D_spacing", {})
    assert law is None and "`a`" in why


# ----------------------------------------------------------- what is mapped

def test_tof_x_axis_calibration_is_tzero_difc_difa_with_its_flags(tmp_path):
    """Measured: `Xo = t0 + t1·d + t2·d²` exactly. A name is a refine flag."""
    _, bank = _bank(tmp_path)
    cal = {k: (p.value, p.vary) for k, p in bank.calibration.items()}
    # WP-2341 B2: the reader carries the file's flag again
    assert cal == {"tzero": (7.5, None), "difc": (10000.0, None),
                   "difa": (-3.25, None), "difb": (0.0, False)}


def test_pk_xo_in_an_argument_free_macro_is_the_calibration(tmp_path):
    """The archive's form: `pk_xo` written inside a user macro the bank
    invokes. The values come from the declarations, as do the flags."""
    head = ('macro tof_axis { pk_xo = zero + difc D_spacing + difa D_spacing^2; }\n'
            'xdd "bank.xye"\n  neutron_data\n  TOF_LAM(0.001)\n'
            '  local !zero 3 local difc 9000 local !difa 1.5\n'
            '  tof_axis\n  scale_pks = D_spacing^4;\n')
    _, bank = _bank(tmp_path, head=head, phase=_PHASE + _SHAPE.replace("t1", "difc"))
    cal = {k: (p.value, p.vary) for k, p in bank.calibration.items()}
    # WP-2341 B2: the reader carries the file's flag again
    assert cal == {"tzero": (3.0, None), "difc": (9000.0, None),
                   "difa": (1.5, None), "difb": (0.0, None)}


def test_tof_pv_is_a_tch_pair_that_reproduces_its_fwhm_and_eta(tmp_path):
    """Measured: TOF_PV(fw, F, lor, η, t1) is a pseudo-Voigt of FWHM
    10⁻⁵·F·t1·d and fraction η. The imported σ² and γ must give exactly that
    back through rietx's own TCH blend, at every d."""
    _, bank = _bank(tmp_path)
    p = {k: v.value for k, v in bank.profile.items()}
    for d in (0.4, 1.0, 2.5, 6.0):
        sig2 = p["sig0"] + p["sig1"] * d ** 2 + p["sig2"] * d ** 4
        gam = p["gam0"] + p["gam1"] * d + p["gam2"] * d ** 2
        fwhm, eta = tch_gamma_eta(np.array(math.sqrt(8 * math.log(2) * sig2)),
                                  np.array(gam))
        assert float(fwhm) == pytest.approx(1e-5 * 50 * 10000 * d, rel=1e-9)
        assert float(eta) == pytest.approx(0.3, rel=1e-9)


def test_tof_exponential_is_alpha_on_the_early_side_and_beta_on_the_late(tmp_path):
    """Measured: rate = ln(1000)·(a0 + a1/d^w)/t1, `−` early, `+` late. So
    w = 1 on `−` is α₀ + α₁/d and w = 4 on `+` is β₀ + β₁/d⁴."""
    _, bank = _bank(tmp_path)
    p = {k: v.value for k, v in bank.profile.items()}
    assert p["alpha0"] == pytest.approx(LN1000 * 20 / 10000, rel=1e-12)
    assert p["alpha1"] == pytest.approx(LN1000 * 4 / 10000, rel=1e-12)
    assert p["beta0"] == pytest.approx(LN1000 * 2 / 10000, rel=1e-12)
    assert p["beta1"] == pytest.approx(LN1000 * 0.5 / 10000, rel=1e-12)
    assert not bank.refused


def test_exp_conv_const_is_a_rate_by_its_sign(tmp_path):
    """Measured: `exp_conv_const c` decays at −ln(0.001)/c, late for c > 0."""
    shape = ('    peak_type pv pv_lor 0 pv_fwhm = 3 D_spacing;\n'
             '    exp_conv_const = Ln(0.001) / (0.1 + 0.4 / D_spacing);\n'
             '    exp_conv_const = -Ln(0.001) / (0.03 + 0.002 / D_spacing^4);\n')
    _, bank = _bank(tmp_path, phase=_PHASE + shape)
    p = {k: v.value for k, v in bank.profile.items()}
    assert (p["alpha0"], p["alpha1"]) == pytest.approx((0.1, 0.4), rel=1e-12)
    assert (p["beta0"], p["beta1"]) == pytest.approx((0.03, 0.002), rel=1e-12)
    assert p["sig1"] == pytest.approx(9 / (8 * math.log(2)), rel=1e-12)
    assert p["gam1"] == 0.0


def test_the_range_the_background_and_tof_lam_are_read(tmp_path):
    head = _HEAD + "  bkg @ 10 -2 0.5\n  extra_X_left 40\n"
    _, bank = _bank(tmp_path, head=head)
    assert (bank.start_x, bank.finish_x, bank.tof_lam) == (5000.0, 30000.0, 0.001)
    # WP-2341 B2: the reader carries the file's flag again
    assert [(c.value, c.vary) for c in bank.background] == [
        (10.0, None), (-2.0, None), (0.5, None)]
    assert bank.extra_x == (40.0, 0.5)


def test_a_number_needs_no_digit_after_its_point(tmp_path):
    """``pv_lor 25.e-2`` read as 25, and a ``bkg`` list ended at ``1.e1``."""
    head = _HEAD.replace("TOF_LAM(0.001)", "TOF_LAM(1.e-3)") + "  bkg @ 1.e1 -2.`_1.e-1 5.e-1\n"
    _, bank = _bank(tmp_path, head=head)
    assert bank.tof_lam == 0.001
    assert [c.value for c in bank.background] == [10.0, -2.0, 0.5]
    assert TT._keyword_values("pv_lor @ 25.e-2 pv_fwhm n 3.", "pv_lor") == ["25.e-2"]
    assert TT._keyword_values("pv_lor @ 25.e-2 pv_fwhm n 3.", "pv_fwhm") == ["3."]


@pytest.mark.parametrize("expr, refined", [
    ("2k", ["k"]), ("1.e-3k", ["k"]), ("1e-3 k", ["k"]), ("2.k + e", ["k", "e"]),
    ("1.e-3", []), ("5e-3", []), ("k D_spacing^2", ["k"])])
def test_a_refined_name_is_found_beside_a_number_and_never_in_one(expr, refined):
    from rietx.io.projects.topas import _Read

    reads = {n: _Read(1.0, True, n) for n in ("e", "k")}
    assert TT._refined_in(expr, reads) == refined


# ----------------------------------------------------- what is refused, why

@pytest.mark.parametrize("change, construct", [
    # a stack that is not push/one/bring/one/add-pop is another shape
    (lambda s: s.replace("    TOF_Exponential(!b0", "    push_peak\n    TOF_Exponential(!b0"),
     "peak stack"),
    (lambda s: s + "    user_defined_convolution = X; min 0 max 1\n", "user_defined_convolution"),
    (lambda s: s + "    hat = 2;\n", "hat"),
    (lambda s: s + "    TOF_Exponential(!c0, 9, !c1, 0, 4, t1, +)\n", "late-side exponential"),
    (lambda s: s.replace("    TOF_Exponential(!a0, 20, !a1, 4, 1, t1, -)\n", ""),
     "early-side exponential"),
    (lambda s: s.replace("4, 1, t1, -)", "4, 4, t1, -)"), "early-side exponential"),
    (lambda s: s + "    peak_type fp\n", "peak_type fp"),
    (lambda s: s + "    more_accurate_Voigt\n", "more_accurate_Voigt"),
    (lambda s: s + "    TOF_CS_L(@, 100, t1)\n", "TOF_CS_L"),
    (lambda s: s.replace("site A1 x 0 y 0 z 0 occ Ni 1 beq 0.5",
                         "site A1 x 0 y 0 z 0 occ Ni 1 beq 0.5 mlx 1"), "mlx"),
])
def test_what_rietx_cannot_carry_is_refused_by_name(tmp_path, change, construct):
    """Each is a different function, not a nearby one, so it is refused rather
    than approximated — and named, so the caller knows which."""
    model, bank = _bank(tmp_path, phase=change(_PHASE + _SHAPE))
    assert construct in [c for c, _ in bank.refused]
    with pytest.raises(TopasInpError, match=re.escape(construct)):
        TT.to_tof_refinement(model, dataset=0, two_theta_bank_deg=90.0)


#: The beamline ``GSAS_btb`` form of the same two exponentials: a peak stack,
#: one per member, nothing weighted.
_STACK = ('    TOF_PV(@, 50, @, 0.3, t1)\n'
          '    push_peak\n'
          '    TOF_Exponential(!a0, 20, !a1, 4, 1, t1, -)\n'
          '    bring_2nd_peak_to_top\n'
          '    TOF_Exponential(!b0, 2, !b1, 0.5, 4, t1, +)\n'
          '    add_pop_1st_2nd_peak\n')


def test_the_unweighted_peak_stack_is_the_back_to_back_pair(tmp_path):
    """Measured against TOPAS v6 (``tests/data/tof/topas_stack/``): the
    un-weighted stack is the same pulse as the two exponentials in series, so
    it reads to the same profile and builds, refusing nothing."""
    model, stack = _bank(tmp_path, phase=_PHASE + _STACK)
    (tmp_path / "series").mkdir()
    _, series = _bank(tmp_path / "series")
    assert stack.refused == []
    assert {k: v.value for k, v in stack.profile.items()} == pytest.approx(
        {k: v.value for k, v in series.profile.items()}, rel=1e-15)
    assert stack.sources["peak stack"].startswith("push_peak")
    TT.to_tof_refinement(model, dataset=0, two_theta_bank_deg=90.0)


@pytest.mark.parametrize("weight", ["    scale_top_peak 3\n",
                                    "    set_top_peak_area 0.5\n"])
def test_a_weighted_peak_stack_is_refused_as_a_different_kind(tmp_path, weight):
    """The positive arm: the same stack with one member weighted is a pair with
    a step at the junction (TOPAS's ``scale_top_peak 3`` moves the peak 0.14 of
    its maximum off the pulse, measured), so it is refused by name."""
    phase = _PHASE + _STACK.replace("    add_pop_1st_2nd_peak\n",
                                    weight + "    add_pop_1st_2nd_peak\n")
    model, bank = _bank(tmp_path, phase=phase)
    kw = weight.split()[0]
    assert [c for c, _ in bank.refused] == [kw]
    assert "different kind" in dict(bank.refused)[kw]
    with pytest.raises(TopasInpError, match=kw):
        TT.to_tof_refinement(model, dataset=0, two_theta_bank_deg=90.0)


def test_no_refusal_says_a_stack_is_a_sum_of_two_pulses(tmp_path):
    """The old refusal's reason was wrong (Von Dreele, Jorgensen & Windsor 1982
    eq. 10 *is* the weighted sum) and is gone from the module."""
    import inspect

    assert "sum of two" not in inspect.getsource(TT)


@pytest.mark.parametrize("scale, construct", [
    ("  scale_pks = D_spacing^pow;\n", "scale_pks = D_spacing^pow"),
    ("  scale_pks = Exp(-0.1 D_spacing);\n", "scale_pks = Exp(-0.1 D_spacing)"),
    ("", "scale_pks = D_spacing^4"),        # absent: TOPAS's intensity then has no d⁴
])
def test_a_scale_other_than_d4_is_refused(tmp_path, scale, construct):
    head = _HEAD.replace("  scale_pks = D_spacing^4;\n", scale)
    _, bank = _bank(tmp_path, head=head)
    assert construct in [c for c, _ in bank.refused]


def test_a_calibration_that_is_not_the_four_term_relation_is_refused(tmp_path):
    head = _HEAD.replace("  TOF_x_axis_calibration(!t0, 7.5, t1, 10000, !t2, -3.25)\n",
                         "  local t1 10000\n  pk_xo = t1 D_spacing + 2 D_spacing^3;\n")
    _, bank = _bank(tmp_path, head=head)
    assert "pk_xo" in [c for c, _ in bank.refused]


def test_a_macro_with_arguments_stating_the_shape_is_refused(tmp_path):
    head = ("macro shape(c, v) { prm c v exp_conv_const = c; }\n" + _HEAD)
    phase = _PHASE + _SHAPE + "    shape(!s0, 5)\n"
    _, bank = _bank(tmp_path, head=head, phase=phase)
    assert "macro shape(…)" in [c for c, _ in bank.refused]


def test_phases_of_one_bank_stating_different_shapes_are_refused(tmp_path):
    other = (_PHASE.replace('"P"', '"Q"')
             + _SHAPE.replace("TOF_PV(@, 50", "TOF_PV(@, 60"))
    _, bank = _bank(tmp_path, phase=_PHASE + _SHAPE + other)
    assert "per-phase profile" in [c for c, _ in bank.refused]


def test_to_structure_still_refuses_a_time_of_flight_dataset(tmp_path):
    """The structure of a bank is built through `to_tof_refinement`, which
    converts its scale; `to_structure` says so instead of building it."""
    model, _ = _bank(tmp_path)
    with pytest.raises(TopasInpError, match="to_tof_refinement"):
        to_structure(model)


# ---------------------------------------------------------------- building

def test_the_scale_is_converted_by_the_measured_factor(tmp_path):
    """Measured: TOPAS's reflection intensity is rietx's × 0.01/sin θ_bank at
    one scale, so S_rietx = S_TOPAS · 0.01 / sin θ_bank."""
    model, _ = _bank(tmp_path)
    st, ins = TT.to_tof_refinement(model, dataset=0, two_theta_bank_deg=60.0)
    assert st.phases[0].scale.value == pytest.approx(
        0.001 * 0.01 / math.sin(math.radians(30.0)), rel=1e-15)
    assert ins.source.two_theta_bank_deg == 60.0
    # WP-2341 B2: the reader carries the file's flag again
    assert ins.source.difc.vary is None and ins.source.tzero.vary is None


def test_a_bank_with_refusals_does_not_build(tmp_path):
    model, _ = _bank(tmp_path, phase=_PHASE + _SHAPE + "    hat = 2;\n")
    with pytest.raises(TopasInpError, match="refused rather than approximated"):
        TT.to_tof_refinement(model, dataset=0, two_theta_bank_deg=90.0)


# ----------------------------------------------------------------- writing

def _model(gam=(0.5, 1.2, 0.3), difb=0.0, vary=False):
    P = lambda v, free=False: Parameter(value=float(v), vary=free)  # noqa: E731
    st = Structure(phases=[Phase(
        name="NiO", space_group="Fm-3m",
        cell=Cell(a=P(4.177, True), b=P(4.177), c=P(4.177), alpha=P(90),
                  beta=P(90), gamma=P(90)),
        atoms=[Atom(label="Ni1", species="Ni", x=P(0), y=P(0), z=P(0), occ=P(1),
                    biso=P(0.5, True)),
               Atom(label="O1", species="O", x=P(0.5), y=P(0.5), z=P(0.5),
                    occ=P(1), biso=P(0.7))],
        scale=P(2.5, True))])
    prof = ProfileTOF(alpha0=P(0.1, vary), alpha1=0.45, beta0=0.03,
                      beta1=P(0.004, vary), sig0=2.0, sig1=40.0, sig2=1.5,
                      gam0=gam[0], gam1=gam[1], gam2=gam[2])
    ins = Instrument.tof_neutron_bank(10000.0, two_theta_bank_deg=90.0,
                                      difa=-3.25, tzero=7.5, difb=difb,
                                      profile=prof)
    return st, ins.model_copy(update={"background": BackgroundChebyshev(
        coefficients=[P(10.0), P(-2.0), P(0.5)])})


@pytest.mark.parametrize("gam, difb, vary", [
    ((0.5, 1.2, 0.3), 0.0, False),      # profile type 3
    ((0.0, 0.0, 0.0), 0.0, True),       # type 1, two coefficients free
    ((0.5, 1.2, 0.3), 25.0, False),     # DIFB: the hand-written pk_xo path
])
def test_a_written_bank_reads_back_identical(tmp_path, gam, difb, vary):
    """rietx → `.inp` → rietx: every value and flag the writer states comes
    back bit for bit (and TOPAS computes it to its own truncation floor —
    measured, not asserted here)."""
    st, ins = _model(gam, difb, vary)
    text = TT.from_tof(st, ins, data_file="bank.xye", x_range=(5000.0, 30000.0))
    model = read_topas_inp(_inp(tmp_path, text))
    st2, ins2 = TT.to_tof_refinement(model, dataset=0, two_theta_bank_deg=90.0)
    for key in ("difc", "difa", "tzero", "difb"):
        a, b = getattr(ins.source, key), getattr(ins2.source, key)
        assert a.value == b.value, key
        # WP-2341 B2: the reader carries the file's flag again
        # (a DIFB the file does not state is held by the reader, not read)
        assert b.vary is (False if key == "difb" and b.value == 0.0 else None), key
    for key in ProfileTOF.model_fields:
        a, b = getattr(ins.source.profile_tof, key), getattr(ins2.source.profile_tof, key)
        assert a.value == b.value, key
        # WP-2341 B2: the reader carries the file's flag again
        assert b.vary is None, key
    assert [c.value for c in ins2.background.coefficients] == [10.0, -2.0, 0.5]
    assert st2.phases[0].scale.value == st.phases[0].scale.value
    assert [(at.x.value, at.biso.value) for at in st2.phases[0].atoms] == [
        (at.x.value, at.biso.value) for at in st.phases[0].atoms]
    # WP-2341 B2: the reader carries the file's flag again
    assert all(at.biso.vary is None for at in st2.phases[0].atoms)


def test_the_writer_states_nothing_topas_refuses(tmp_path):
    """Two of TOPAS's own refusals, measured: `+ -c` is "Invalid equation",
    and a parameter declared twice stops the run. And never `fp` or `xo_Is`."""
    st, ins = _model()
    text = TT.from_tof(st, ins, data_file="bank.xye", x_range=(5000.0, 30000.0))
    assert not re.search(r"[-+]\s+-", text)
    names = re.findall(r"\bprm\s+[!@]?(\w+)", text) + re.findall(
        r"[!@](\w+)\s*,", text.split("TOF_x_axis_calibration(")[1].split(")")[0])
    assert len(names) == len(set(names))
    assert "peak_type pv" in text and "fp" not in text.split() and "xo_Is" not in text


# ------------------------------------ a law judged over the range the file states

#: The shape of ``test_exp_conv_const_is_a_rate_by_its_sign``: every law
#: stated as an equation the reader evaluates.  ``{f}``, ``{l}``, ``{a}`` and
#: ``{b}`` each take a term added to one of them.
_LAWS = ("    peak_type pv pv_lor = 0.3{l}; pv_fwhm = 3 D_spacing{f};\n"
         "    exp_conv_const = Ln(0.001) / (0.1 + 0.4 / D_spacing{a});\n"
         "    exp_conv_const = -Ln(0.001) / (0.03 + 0.002 / D_spacing^4{b});\n")
_CAL = "  TOF_x_axis_calibration(!t0, 7.5, t1, 10000, !t2, -3.25)\n"
_CAL_EQ = "  pk_xo = 7.5 + 10000 D_spacing - 3.25 D_spacing^2{t};\n"
#: Terms no sum of powers of d makes, under 1e-34 over 0.25 to 8 Å.
_SHORT = " + 0.1 Exp(-4000 (D_spacing - 0.11)^2)"
_LONG = " + 0.1 Exp(20 (D_spacing - 12))"


def _judged(tmp_path, ends, cal=_CAL, macros="", **terms):
    laws = dict.fromkeys("flabt", "") | terms
    head = macros + _HEAD.replace("start_X 5000 finish_X 30000", ends)
    head = head.replace(_CAL, cal.format(**laws))
    return _bank(tmp_path, head=head, phase=_PHASE + _LAWS.format(**laws))


@pytest.mark.parametrize("ends, term, out", [
    ("start_X 1000 finish_X 30000", _SHORT, (0.099, 0.25)),
    ("start_X 5000 finish_X 120000", _LONG, (8, 12.06)),
    ("start_X 1000", _SHORT, (0.099, 0.25)),    # one end: the other is the data's
    ("finish_X 120000", _LONG, (8, 12.06)),
    ("start_X 0 finish_X 30000", _SHORT, (0.007, 0.25)),       # before any peak
    ("start_X 5000 finish_X 1e9", _LONG, (8, 257)),            # after every peak
    ("start_X 2400 finish_X 30000 extra_X_left 1500", _SHORT, (0.08, 0.25)),
])
@pytest.mark.parametrize("law, construct", [
    ("f", "peak width"), ("l", "peak width"), ("a", "early-side exponential"),
    ("b", "late-side exponential"), ("t", "pk_xo")])
def test_a_law_that_departs_only_where_the_bank_reaches_is_refused(
        tmp_path, law, construct, ends, term, out):
    """A law no powers of d make is judged on 0.25 to 8 Å and on out to the
    ends the file states.  One that agrees with rietx's over the first alone
    used to be read as rietx's, with the term lost and nothing said."""
    model, bank = _judged(tmp_path, ends, _CAL_EQ if law == "t" else _CAL,
                          **{law: term})
    assert [c for c, _ in bank.refused] == [construct]
    (why,) = [w for _, w in bank.refused]
    d = re.search(r"over d = 0.25 to 8 Å and departs from it at d = (\S+) Å", why)[1]
    assert out[0] < float(d) < out[1]
    with pytest.raises(TopasInpError, match="departs from it at d"):
        TT.to_tof_refinement(model, dataset=0, two_theta_bank_deg=90.0)


@pytest.mark.parametrize("term", [
    " + 100 Sqrt((10 - D_spacing)^2)", " + 100 ((10 - D_spacing)^2)^0.5",
    " + 1e-25 D_spacing^20"])
def test_a_calibration_is_judged_by_its_values_whatever_it_is_written_with(
        tmp_path, term):
    """None takes a function of D_spacing, and each leaves rietx's law past 8 Å:
    the kink of a root at 10 Å, a power under 1e-9 of the flight time at 8 Å."""
    for ends, refused in (("start_X 5000 finish_X 200000", ["pk_xo"]),
                          ("start_X 5000 finish_X 30000", [])):
        _, bank = _judged(tmp_path, ends, _CAL_EQ, t=term)
        assert [c for c, _ in bank.refused] == refused


@pytest.mark.parametrize("term", [
    " + 0.001 (Sqrt((10 - D_spacing)^2) + D_spacing - 10)", " + (D_spacing/20)^30"])
@pytest.mark.parametrize("law, construct", [
    ("f", "peak width"), ("l", "peak width"), ("a", "early-side exponential"),
    ("b", "late-side exponential")])
def test_a_law_of_powers_and_roots_is_judged_past_the_long_end(
        tmp_path, law, construct, term):
    """A kink at 10 Å and a power under 1e-9 at 8 Å, both without a function."""
    for ends, refused in (("start_X 5000 finish_X 260000", [construct]),
                          ("start_X 5000 finish_X 30000", [])):
        assert [c for c, _ in _judged(tmp_path, ends, **{law: term})[1].refused] == refused


@pytest.mark.parametrize("rate", ["0.03 + 1e-16 / D_spacing^4",
                                  "0.71553975528362934 + 3.0353221052651159e-11 / D_spacing^4"])
def test_a_small_decay_term_is_not_refused_for_its_rounding(tmp_path, rate):
    """1/d⁴ at 0.0078 Å is a million times that at 0.25 Å, and so is what the
    fit rounds β₁ by."""
    shape = _LAWS.format(**dict.fromkeys("flab", "")).replace(
        "0.03 + 0.002 / D_spacing^4", rate)
    head = _HEAD.replace("start_X 5000", "start_X 0")
    assert not _bank(tmp_path, head=head, phase=_PHASE + shape)[1].refused


def test_a_fraction_held_to_zero_is_judged_where_it_leaves_it(tmp_path):
    """Negative over 0.25 to 8 Å, which a pseudo-Voigt reads as Gaussian, and
    0.6 at 15 Å: no function of D_spacing, and no Gaussian."""
    shape = re.sub(r"pv_lor[^;]*;", "pv_lor = 0.1 (D_spacing - 9);",
                   _LAWS.format(**dict.fromkeys("flab", "")))
    shape = re.sub(r"pv_fwhm[^;]*;", "pv_fwhm = 20 D_spacing;", shape)
    for end, refused in (("150000", ["peak width"]), ("30000", [])):
        head = _HEAD.replace("finish_X 30000", f"finish_X {end}")
        _, bank = _bank(tmp_path, head=head, phase=_PHASE + shape)
        assert [c for c, _ in bank.refused] == refused


@pytest.mark.parametrize("law, construct, term", [
    ("t", "pk_xo", " + (4 - D_spacing)^0.5"), ("t", "pk_xo", " + 1/(D_spacing - 8)"),
    ("t", "pk_xo", " + D_spacing^400"), ("f", "peak width", " + (4 - D_spacing)^0.5"),
    ("l", "peak width", " + 1/(D_spacing - 8)"),
    ("a", "early-side exponential", " + 0.01 (4 - D_spacing)^0.5"),
    ("t", "pk_xo", " + (1 - Ln(D_spacing))^0.5"),
    ("b", "late-side exponential", " + 0.01 (1 - Ln(D_spacing))^0.5"),
    ("b", "late-side exponential", " + 0.01 Ln(4 - D_spacing)")])
def test_a_law_with_no_real_value_at_some_d_is_refused_by_name(
        tmp_path, law, construct, term):
    """Real at 1 Å and not at 8: the bank is refused, and the file still reads."""
    _, bank = _judged(tmp_path, "start_X 5000 finish_X 30000",
                      _CAL_EQ if law == "t" else _CAL, **{law: term})
    assert construct in [c for c, _ in bank.refused]


@pytest.mark.parametrize("ends, macros", [
    ("Win", "macro Win { start_X 2400 finish_X 30000 extra_X_left 1500 }\n"),
    ("start_X 2400 finish_X 30000 extra_X_left = 3 500;", "")])
def test_an_extra_range_is_read_as_the_ends_are(tmp_path, ends, macros):
    _, bank = _judged(tmp_path, ends, macros=macros, f=_SHORT)
    assert bank.extra_x == (1500.0, 0.5)
    assert [c for c, _ in bank.refused] == ["peak width"]


def test_a_decay_that_vanishes_at_long_d_hides_nothing_at_short_d(tmp_path):
    """β₀ = 0: the decay takes 1e7 µs at 8 Å, which must not set what counts
    as agreement at 0.1 Å, where it takes 0.3 µs."""
    shape = _LAWS.format(**dict.fromkeys("flab", "")).replace(
        "(0.03 + 0.002 / D_spacing^4)",
        "(0.002 / D_spacing^4 + 0.01 Exp(-4000 (D_spacing - 0.11)^2))")
    head = _HEAD.replace("start_X 5000", "start_X 1000")
    _, bank = _bank(tmp_path, head=head, phase=_PHASE + shape)
    assert [c for c, _ in bank.refused] == ["late-side exponential"]


@pytest.mark.parametrize("ends", ["", "start_X 5000 finish_X 30000",
                                  "start_X 5000", "finish_X 79799"])
def test_with_no_end_outside_the_fixed_range_decides(tmp_path, ends):
    """0.25 to 8 Å is the whole of it where the file states no end beyond it,
    the data file's range being unread here."""
    _, bank = _judged(tmp_path, ends, f=_SHORT + _LONG)
    assert not bank.refused


@pytest.mark.parametrize("sig, gam, alpha, beta", [
    # σ² of 0.0001 to 2.8e5 µs²: what is rounding at 8 Å is not at 0.1 Å
    ((0.000143, 0.00645, 69.3), (0.0147, 0.000159, 0.0), (0.1, 0.4), (0.03, 0.002)),
    ((0.0, 9.0, 0.0), (5.0, -0.5, 0.0), (0.1, 0.4), (0.03, 0.002)),    # γ < 0 past 10 Å
    ((1.0, 9.0, 0.0), (-0.5, 3.0, 0.3), (0.1, 0.4), (0.03, 0.002)),    # and under 0.17 Å
    # and so far below that the width is not real past 12 Å, in the file as here
    ((1.0, 1.0, 0.001), (0.0, 4.0, -4 / 9), (0.1, 0.4), (0.03, 0.002)),
    ((0.0, 9.0, 0.0), (0.0, 0.0, 0.0), (-0.01, 0.2), (1e-6, 0.3)),     # α < 0 past 20 Å
    ((0.0, 0.0, 2.0), (0.0, 0.0, 0.0), (0.0, 0.9), (0.0, 0.002)),
])
@pytest.mark.parametrize("ends", ["start_X 1000 finish_X 260000",
                                  "start_X LO finish_X LO"])
def test_a_written_law_reads_back_whatever_its_size_or_sign(
        tmp_path, ends, sig, gam, alpha, beta):
    st, ins = _model(gam=gam)
    values = dict(zip(("sig0", "sig1", "sig2", "alpha0", "alpha1", "beta0", "beta1"),
                      sig + alpha + beta))
    pr = ins.source.profile_tof
    pr = pr.model_copy(update={k: getattr(pr, k).model_copy(update={"value": v})
                               for k, v in values.items()})
    ins = ins.model_copy(update={"source": ins.source.model_copy(
        update={"profile_tof": pr})})
    text = TT.from_tof(st, ins, data_file="bank.xye", x_range=(1000.0, 260000.0),
                       extra_x=(100.0, 100.0))
    text = re.sub(r"start_X\s+\S+\s+finish_X\s+\S+", ends, text)
    assert ends in text and "TOF_Exponential" not in text
    path = tmp_path / "back.inp"
    path.write_text(text, encoding="utf-8")
    bank = read_topas_inp(path).tof_banks[0]
    assert not bank.refused
    for key, v in (values | dict(zip(("gam0", "gam1", "gam2"), gam))).items():
        assert bank.profile[key].value == pytest.approx(v, rel=1e-6, abs=1e-9)


def _two_ranges(tmp_path, ends, between="", after="", term=_SHORT,
               opener=None, head=""):
    """Two datasets of one file, ``ends`` the range each states itself, with
    text between them and after them; ``term`` is in the width of both."""
    laws = _LAWS.format(**(dict.fromkeys("flab", "") | {"f": term}))
    one, two = (_HEAD.replace("start_X 5000 finish_X 30000", e) + _PHASE + laws
                for e in ends)
    path = tmp_path / "two.inp"
    text = head + one + between + two + after
    if opener:
        text = re.sub(r"\bxdd\s+\S+", opener, text)
        assert text.count(opener) == 2
    path.write_text(text, encoding="utf-8")
    return list(read_topas_inp(path).tof_banks.values())


@pytest.mark.parametrize("loop", [
    "for xdds { start_X 1000 finish_X 30000 }\n",
    "for xdds 1 to 2 { start_X 1000 finish_X 30000 }\n",
    "macro Range { start_X 1000 finish_X 30000 }\nfor xdds { Range }\n"])
def test_a_range_a_loop_states_is_read_for_the_banks_it_reaches(tmp_path, loop):
    for term, refused in ((_SHORT, ["peak width"]), ("", [])):
        banks = _two_ranges(tmp_path, ("", ""), after=loop, term=term)
        assert [(b.start_x, b.finish_x) for b in banks] == [(1000.0, 30000.0)] * 2
        assert [[c for c, _ in b.refused] for b in banks] == [refused] * 2


@pytest.mark.parametrize("between, after, reached", [
    # a loop reaches the datasets opened above it and none below
    ("for xdds { start_X 1000 }\n", "", [1000.0, 5000.0]),
    # `N to M` counts them from 1, wherever the loop is written
    ("", "for xdds 1 to 1 { start_X 1000 }\n", [1000.0, 5000.0]),
    ("", "for xdds 2 to 2 { start_X 1000 }\n", [None, None]),
])
def test_a_loop_says_nothing_of_a_bank_it_does_not_reach(
        tmp_path, between, after, reached):
    """A loop's range used to make the range of every bank in the file
    unknown, and one written in a bank it does not reach to be read as its."""
    banks = _two_ranges(tmp_path, ("finish_X 30000", "start_X 5000 finish_X 30000"),
                       between, after)
    assert [b.start_x for b in banks] == reached
    if reached[1] is None:          # the second states 5000 and the loop 1000
        assert not banks[0].refused
        (why,) = [w for _, w in banks[1].refused]
        assert "`start_X 5000` and `start_X 1000`, which differ" in why
    else:
        assert [[c for c, _ in b.refused] for b in banks] == [["peak width"], []]


@pytest.mark.parametrize("macro, call, reads", [
    ("macro R { for xdds { start_X 1000 } }\n", "R\n", (1000.0, 1000.0)),
    ("macro R { for xdds 1 to 1 { start_X 1000 } }\n", "R\n", (1000.0, None)),
    ("macro Q { R }\nmacro R { for xdds 2 to 2 { start_X 1000 } }\n", "Q\n", (None, 1000.0)),
    ("macro R(a) { for xdds { start_X a } }\n", "R(1000)\n", ("?", "?")),
])
def test_a_loop_in_a_macro_reaches_the_banks_above_the_call(
        tmp_path, macro, call, reads):
    """It was read as the calling dataset's alone, whatever it reaches."""
    banks = _two_ranges(tmp_path, ("finish_X 30000",) * 2, after=macro + call)
    for bank, at in zip(banks, reads):
        assert bank.start_x == (None if at == "?" else at)
        assert [c for c, _ in bank.refused] == (["peak width"] if at else [])
        assert ("does not read" in str(bank.refused)) is (at == "?")


@pytest.mark.parametrize("loop, reached", [
    ("for xdds 1 to 1 { start_X 1000 }\n", [1000.0, 5000.0]),
    # a dataset made from an equation is not one this reader counts
    ("yobs_eqn !lab = 1; min 1 max 2 del 1\nfor xdds 1 to 1 { start_X 1000 }\n",
     [None, None])])
def test_a_loop_counts_the_datasets_a_data_file_macro_opens(tmp_path, loop, reached):
    banks = _two_ranges(tmp_path, ("finish_X 30000", "start_X 5000 finish_X 30000"),
                       after=loop, opener='XYE("bank.xye")')
    assert [b.start_x for b in banks] == reached


@pytest.mark.parametrize("head, after, starts", [
    # a name each loop declares for itself
    ("", "for xdds 1 to 1 { local Lo 5000; start_X = Lo; }\n"
     "for xdds 2 to 2 { local Lo 1000; start_X = Lo; }\n", ("?", "?")),
    # one number printed for two datasets is not known to be each one's
    ("", "for xdds { local Lo 5000; start_X = Lo;: 1000 }\n", ("?", "?")),
    ("macro R { start_X = If(1, 5000, 2);: 1000 }\n", "for xdds { R }\n", ("?", "?")),
    ("", "for xdds { if 0 { start_X 9000 } }\n", ("?", "?")),
    ("", "if 0 {\nfor xdds { start_X 9000 }\n}\n", ("?", "?")),
    ("macro C { if 0 { start_X 9000 } }\n", "for xdds { C }\n", ("?", "?")),
    ("", "for xdds { start_X 1000 if 0 { bkg @ 0 0 } }\n", (1000.0, 1000.0)),
    # a dataset opened where this reader does not count it
    ('macro Mon { xdd "mon.xye" }\nMon\n',
     "for xdds 2 to 2 { start_X 1000 }\n", ("?", "?")),
    ('prm q 1 xdd "mon.xye"\n', "for xdds 2 to 2 { start_X 1000 }\n", ("?", "?")),
    ('macro Mon { xdd "mon.xye" }\nMon\n',
     "for xdds { start_X 1000 }\n", (1000.0, 1000.0)),
    # a macro no call reaches, named in a string of one that is called
    ('macro Range { for xdds { start_X 1000 } }\n'
     'macro Save { out "Range.txt" }\n', "Save\n", (None, None)),
])
def test_a_loops_range_is_given_to_a_bank_only_where_that_is_certain(
        tmp_path, head, after, starts):
    banks = _two_ranges(tmp_path, ("finish_X 30000",) * 2, after=after, head=head)
    assert [b.start_x for b in banks] == [None if x == "?" else x for x in starts]
    for bank, at in zip(banks, starts):
        assert ("does not read" in str(bank.refused)) is (at == "?")
        assert bool(bank.refused) is (at is not None)


@pytest.mark.parametrize("beside", [
    "{} bkg @ 0 0", "{} scale_pks = D_spacing^4;", "{} for strs {{ scale_pks = D_spacing^4; }}",
    "for strs {{ {} scale_pks = D_spacing^4; }}"])
@pytest.mark.parametrize("stated, start", [
    ("start_X = Xm;: 1000", None), ("prm Lo = If(1, 1000, 2);: 1000 start_X = Lo;", None),
    ("if 0 { start_X 1000 }", None), ("start_X 1000", 1000.0)])
def test_what_else_a_loop_states_does_not_change_the_range_it_gives(
        tmp_path, beside, stated, start):
    """A loop that states something of the model (here ``scale_pks``) has its text
    written into each dataset, where its range read as that dataset's own."""
    banks = _two_ranges(tmp_path, ("finish_X 30000",) * 2,
                       after=f"for xdds {{ {beside.format(stated)} }}\n")
    assert [b.start_x for b in banks] == [start] * 2
    for bank in banks:
        assert [c for c, _ in bank.refused] == ["peak width"]
        assert ("does not read" in str(bank.refused)) is (start is None)


@pytest.mark.parametrize("loop, starts", [
    ("\nfor xdds { scale_pks = D_spacing^4; } ", [1000, 2000, 3000]),
    (" for strs { scale_pks = D_spacing^4; } ", [1000, 2000, 3000]),     # on the last card's line
    (" for xdds { for strs { scale_pks = D_spacing^4; } } ", [1000, 2000, 3000]),
    ("\nfor xdds { start_X 1000 scale_pks = D_spacing^4; } ", [1000, 2000, 3000]),
    ("\nfor xdds { start_X 1500 scale_pks = D_spacing^4; } ", [None, 2000, 3000]),    # 1000 and 1500
    ("\nfor strs { extra_X_left 300 scale_pks = D_spacing^4; } ", [1000, 2000, 3000]),
])
def test_a_dataset_opened_on_the_line_a_loop_ends_keeps_its_own_range(tmp_path, loop, starts):
    """The reader sees that dataset only once the loop is expanded.  What the loop states is not that dataset's."""
    one, two, three = (
        _HEAD.replace("start_X 5000 finish_X 30000", f"start_X {x} finish_X 30000") + _PHASE
        + _LAWS.format(**dict.fromkeys("flab", "")) for x in (1000, 2000, 3000))
    path = tmp_path / "three.inp"
    path.write_text(f"{one.rstrip()}{loop}{two}{three}", encoding="utf-8")
    banks = read_topas_inp(path).tof_banks.values()
    assert [bank.start_x for bank in banks] == starts
    assert [bank.extra_x for bank in banks] == [(300.0, 0.5) if "extra_X" in loop else None, None, None]


@pytest.mark.parametrize("macro", [
    "macro Bkg(c) { fit_obj = c Exp(-(X - Get(start_X)) / 100); }\n",
    "macro Bkg(c) {\n#ifdef LONG\nprm q = Get( start_X );\n#endif\n}\n",
    'macro Bkg(c) { out "a.txt" Out_String("start_X finish_X\\n") }\n',
    'macro Bkg { out "a.txt" Out_String("start_X finish_X\\n") }\n'])
def test_a_macro_that_only_names_an_end_states_none(tmp_path, macro):
    call = "Bkg(3)" if "(c)" in macro else "Bkg"
    _, bank = _judged(tmp_path, f"start_X 5000 finish_X 30000 {call}", macros=macro,
                      f=_SHORT)
    assert (bank.start_x, bank.finish_x, bank.refused) == (5000.0, 30000.0, [])


def test_a_loop_whose_instances_do_not_read_leaves_the_banks_above_unknown(tmp_path):
    banks = _two_ranges(tmp_path, ("finish_X 30000", "start_X 5000 finish_X 30000"),
                       between="macro First { 1 to 1 }\nfor xdds First { start_X 1000 }\n")
    assert [b.start_x for b in banks] == [None, 5000.0]
    assert not banks[1].refused
    (why,) = [w for _, w in banks[0].refused]
    assert "`for xdds First`" in why


@pytest.mark.parametrize("ends, read", [
    ("start_X = Xm;: 1000 finish_X = Xn; : 3.e4", (1000.0, 30000.0)),
    ("start_X @ = Xm;: 1000` finish_X 30000", (1000.0, 30000.0)),
    # an equation that evaluates is the file's own, and what TOPAS would use
    ("start_X = 2 500;: 5000 finish_X 30000", (1000.0, 30000.0))])
def test_an_end_reads_as_the_value_topas_printed_after_its_equation(
        tmp_path, ends, read):
    for term, refused in ((_SHORT, ["peak width"]), ("", [])):
        _, bank = _judged(tmp_path, ends, f=term)
        assert (bank.start_x, bank.finish_x) == read
        assert [c for c, _ in bank.refused] == refused
        assert not any("does not read" in why for _, why in bank.refused)


@pytest.mark.parametrize("law, construct", [
    ("f", "peak width"), ("l", "peak width"), ("a", "early-side exponential"),
    ("b", "late-side exponential"), ("t", "pk_xo")])
@pytest.mark.parametrize("ends, keyword, words", [
    ("start_X = If(1, 1000, 2); finish_X 30000", "start_X",
     "`start_X = If(1, 1000, 2);`"),
    ("start_X 5000 finish_X HI", "finish_X", "`finish_X HI`"),
    ("start_X 5000 start_X 1000 finish_X 30000", "start_X",
     "`start_X 5000` and `start_X 1000`"),
    ("start_X @ LO finish_X 30000", "start_X", "`start_X @ LO`"),
    ("start_X !Xs\n LO finish_X 30000", "start_X", "`start_X !Xs LO`"),
    ("Window(1000) finish_X 30000", "start_X", "macro `Window`"),
])
def test_a_law_that_can_bend_is_refused_where_an_end_does_not_read(
        tmp_path, law, construct, ends, keyword, words):
    """Exp of d agrees with rietx's law over 0.25 to 8 Å and may leave it where
    the bank reaches, and the file's word on how far that is does not read.
    The same law with that end as a number is judged, and reads."""
    macros = "macro Window(a) { start_X a }\nmacro HI { 30000 }\n"
    cal = _CAL_EQ if law == "t" else _CAL
    model, bank = _judged(tmp_path, ends, cal, macros, **{law: _SHORT})
    assert [c for c, _ in bank.refused] == [construct]
    (why,) = [w for _, w in bank.refused]
    other = {"start_X": "finish_X", "finish_X": "start_X"}[keyword]
    assert words in why and f"give {keyword} once" in why and other not in why
    assert "Exp(-4000 (D_spacing - 0.11)^2)" in why
    with pytest.raises(TopasInpError, match=f"give {keyword} once"):
        TT.to_tof_refinement(model, dataset=0, two_theta_bank_deg=90.0)
    model, bank = _judged(tmp_path, "start_X 5000 finish_X 30000", cal, macros,
                          **{law: _SHORT})
    assert not bank.refused
    TT.to_tof_refinement(model, dataset=0, two_theta_bank_deg=90.0)


def test_the_range_refusal_shows_the_law_behind_a_name(tmp_path):
    _, bank = _bank(tmp_path, head=f"prm w = 3 D_spacing{_SHORT};\n" + _HEAD.replace(
        "start_X 5000", "start_X LO"), phase=_PHASE + _LAW_SHAPE.format(width="w"))
    (why,) = [w for _, w in bank.refused]
    assert f"`w`, where `w = 3 D_spacing{_SHORT}`, follows" in why


def test_a_macros_law_is_not_judged_by_the_range(tmp_path):
    """A sum of powers of d by definition, here one whose rate changes sign at
    20 Å: it reads as it does where the file states no range."""
    shape = _SHAPE.replace("TOF_Exponential(!a0, 20, !a1, 4, 1, t1, -)",
                           "TOF_Exponential(!a0, -20, !a1, 400, 1, t1, -)")
    assert shape != _SHAPE
    got = [_bank(tmp_path, head=_HEAD.replace("start_X 5000 finish_X 30000", ends),
                 phase=_PHASE + shape)[1] for ends in ("", "start_X 1000 finish_X 260000")]
    assert not got[1].refused and got[0].profile == got[1].profile


@pytest.mark.parametrize("ends", [
    "start_X 1000 finish_X 30000", "start_X 5000 finish_X 260000",
    "start_X 90000", "finish_X 1.e3", "start_X 0 finish_X 1e9",
    "start_X = 2 500; finish_X = 40 Sqrt(1e6);",
    "start_X = If(1, 5, 2); finish_X = 1000 D_spacing;", "Window(1000, 2e5)"])
@pytest.mark.parametrize("terms", [{}, dict(f=" + 0 Sqrt(D_spacing^2)", b=" + 0^(2 + 1)")])
@pytest.mark.parametrize("cal", [
    _CAL, _CAL_EQ, "  pk_xo = 7.5 + 10000 D_spacing - 3.25 D_spacing^2 + 25 / D_spacing;\n",
    "  pk_xo = 10000 D_spacing - 500 D_spacing^2 - 4 / D_spacing;\n"])   # turns at 10 Å
def test_a_law_of_rietxs_own_reads_the_same_at_any_range(tmp_path, ends, cal, terms):
    macros = "macro Window(a, b) { start_X a finish_X b }\n"
    want = _judged(tmp_path, "start_X 5000 finish_X 30000", cal, macros)[1]
    model, bank = _judged(tmp_path, ends, cal, macros, **terms)
    assert not bank.refused
    assert (bank.calibration, bank.profile) == (want.calibration, want.profile)
    TT.to_tof_refinement(model, dataset=0, two_theta_bank_deg=90.0)


def test_the_judged_grid_runs_out_to_the_stated_ends(tmp_path):
    """Both ends included, no coarser than 0.25 to 8 Å is sampled, and placed
    by bisection: ``TOFSource.d_from_tof`` does not converge at this one."""
    model, bank = _judged(
        tmp_path, "start_X 1010 finish_X 120000",
        "  pk_xo = 7.5 + 10000 D_spacing - 3.25 D_spacing^2 + 25 / D_spacing;\n")
    source = TT.to_tof_refinement(model, dataset=0, two_theta_bank_deg=90.0)[1].source
    with pytest.raises(ValueError, match="did not converge"):
        source.d_from_tof(1010.0)
    d = np.sort(np.concatenate([TT._beyond(bank), TT._D_SAMPLES]))
    assert source.tof_from_d(d[[0, -1]]) == pytest.approx([1009.5, 120000.5])
    fixed = np.diff(np.log(TT._D_SAMPLES)).max()
    assert np.diff(np.log(d)).max() <= fixed * (1 + 1e-9)


@pytest.mark.parametrize("ends, macros, read", [
    # read: a number, an equation that is one, an argument-free macro
    ("start_X 1.e3 finish_X 30000", "", (1000.0, 30000.0)),
    ("start_X = 2 500; finish_X 30000", "", (1000.0, 30000.0)),
    ("Window", "macro Window { start_X 1000 finish_X 30000 }\n", (1000.0, 30000.0)),
    ("Outer", "macro Outer { Window }\nmacro Window { start_X 1000 finish_X 30000 }\n",
     (1000.0, 30000.0)),
    ("start_X @ 1.e3 finish_X 30000", "", (1000.0, 30000.0)),
    ("start_X 1000 finish_X 30000 prm q = Get(start_X);", "", (1000.0, 30000.0)),
    # stated, and not known here
    ("start_X LO finish_X 30000", "macro LO { 1000 }\n", (None, 30000.0)),
    ("start_X @ finish_X 30000", "", (None, 30000.0)),
    ("start_X 5000 finish_X 30000 Window", "macro Window { start_X 1000 }\n",
     (None, 30000.0)),
    ("start_X = If(1, 1000, 2); finish_X 30000", "", (None, 30000.0)),
    ("start_X = Ln((5 - 10)^0.5); finish_X 30000", "", (None, 30000.0)),
    ("start_X = 1000 D_spacing; finish_X 30000", "", (None, 30000.0)),
    ("start_X 5000 start_X 1000 finish_X 30000", "", (None, 30000.0)),
    ("Window(1000)", "macro Window(a) { start_X a finish_X 30000 }\n", (None, None)),
    ("Window", "macro Window {\n#ifdef LONG\nstart_X 1000\n#else\nstart_X 5000\n"
     "#endif\nfinish_X 30000\n}\n", (None, None)),
    ("Window", "#prm n = 2;\nmacro Window {\n#if (n == 1)\nstart_X 1000\n#else\n"
     "start_X 5000\n#endif\nfinish_X 30000\n}\n", (None, None)),
    ("Window", "macro Five { start_X 5000 }\nmacro Window {\n#ifdef LONG\nFive\n"
     "#endif\nfinish_X 30000\n}\n", (None, None)),
    ("Window", "#ifdef LONG\nmacro Window { start_X 5000 finish_X 30000 }\n#else\n"
     "macro Window { start_X 1000 finish_X 30000 }\n#endif\n", (None, None)),
])
def test_an_end_this_reader_cannot_read_is_not_guessed(tmp_path, ends, macros, read):
    """A law that departs below 0.25 Å is refused where ``start_X`` reads, for
    departing there; where it does not, because it may.  A law of powers of d
    reads either way."""
    _, bank = _judged(tmp_path, ends, macros=macros, f=_SHORT)
    assert (bank.start_x, bank.finish_x) == read
    assert [c for c, _ in bank.refused] == ["peak width"]
    for end, at in zip(("start_X", "finish_X"), read):
        assert (end in bank.refused[0][1].partition(" give ")[2]) is (at is None)
    assert not _judged(tmp_path, ends, macros=macros)[1].refused


@pytest.mark.parametrize("ends, terms, refused", [
    # a bank from 20 to 25 Å: a term at 12 Å is not in it
    ("start_X 200000 finish_X 250000", dict(f=" + 0.1 Exp(-40 (D_spacing - 12)^2)"), []),
    ("start_X 5000 finish_X 30000", dict(f=" + 0.1 / (1 + 10^(50 D_spacing))"), []),
    # past 10 Å the decay turns into a rise of the same length
    ("start_X 5000 finish_X 260000", dict(b=") (Abs(10 - D_spacing) / (10 - D_spacing)"),
     ["late-side exponential"]),
    ("start_X 5000 finish_X 1e300", dict(f=" + 0 Exp(-D_spacing)"), []),
    ("start_X 1e-322 finish_X 30000", dict(f=" + 0 Exp(-D_spacing)"), []),
])
def test_a_law_is_judged_only_where_the_bank_is(tmp_path, ends, terms, refused):
    assert [c for c, _ in _judged(tmp_path, ends, **terms)[1].refused] == refused


@pytest.mark.parametrize("term, bends", [
    ("+ Exp(-D_spacing)", True), ("+ Ln(2 + (D_spacing))", True), ("+ Abs(q)", True),
    ("+ q", True), ("2^D_spacing", True), ("2^-(1 + D_spacing)", True),
    ("+ 2^Exp(D_spacing)", True), ("2^2^D_spacing", True),
    ("Exp(2) D_spacing", False), ("Exp(p) + D_spacing", False), ("Sqrt(D_spacing)", False),
    ("(1 + D_spacing)^0.2", False), ("D_spacing^2 Ln(0.001)", False),
    ("Ln(0.001) / (0.1 + 0.4 / D_spacing)", False), ("+ s", False)])
def test_which_laws_a_range_can_matter_for(term, bends):
    names = {"p": 2.0, "q": "3 Sin(r)", "r": "D_spacing", "s": "2 r + p"}
    assert TT._bends(TT._Eq("3 D_spacing " + term, names)) is bends


def test_a_calibration_behind_an_if_in_a_macro_stays_refused(tmp_path):
    """Neither branch is taken: the macro's two ``pk_xo`` are two statements."""
    _, bank = _judged(
        tmp_path, "start_X 5000 finish_X 30000", "  Cal\n",
        "#prm n = 2;\nmacro Cal {\n#if (n == 1)\npk_xo = 7.5 + 10000 D_spacing;\n"
        "#else\npk_xo = 7.5 + 20000 D_spacing;\n#endif\n}\n")
    assert "TOF_x_axis_calibration / pk_xo" in [c for c, _ in bank.refused]


# ---------------------------------------------- the extra range a writer states

def test_the_writer_names_the_extra_range_rietx_keeps(tmp_path):
    """TOPAS generates reflections only within extra_X of the range (default
    0.5); rietx keeps a peak whose window reaches in. Without this a peak just
    below start_X was missing on the TOPAS side (measured, 6e-3 of the max)."""
    st, ins = _model()
    text = TT.from_tof(st, ins, data_file="bank.xye", x_range=(5000.0, 30000.0))
    left = float(re.search(r"extra_X_left (\S+)", text)[1])
    beta = 0.03 + 0.004 / (ins.source.d_from_tof(5000.0)) ** 4
    assert left > -math.log(1e-4) / beta


def test_the_written_extra_range_holds_a_lorentzian_banks_pattern_at_start_x():
    """#1548 review round 3, follow-up 1: ``_extra_x``'s resolution term is
    6σ + 10γ, and a Lorentzian 10 FWHM out is 1/401 of its peak.  Measured
    here on a bank whose peak is all but Lorentzian at start_X (η 0.995,
    γ 21 µs, σ 0.67 µs): rietx's Bragg pattern at start_X, from the
    reflections TOPAS would not generate (it generates only within extra_X
    of the range, tests/data/README.md), as a fraction of the pattern's
    maximum.  Measured 4.2e-5 under the written extra_X_left, 1.08e-4
    without its 10γ term, 1.02e-3 under TOPAS's default of 0.5: so the term
    halves an edge defect already nine times under TOPAS's own 1e-3
    exponential cut, and the default, nine times worse again, is the arm that
    fails."""
    from rietx.model.forward_tof import compile_tof_model
    from rietx.params.vector import ParameterTable
    from rietx.schemas.pattern import PatternData

    start, finish = 5000.0, 30000.0
    st, ins = _model(gam=(10.0, 20.0, 4.0))
    pr = ins.source.profile_tof
    pr = pr.model_copy(update={k: getattr(pr, k).model_copy(update={"value": v})
                               for k, v in (("sig0", 0.2), ("sig1", 1.0), ("sig2", 0.0))})
    ins = ins.model_copy(update={"source": ins.source.model_copy(
        update={"profile_tof": pr})})
    src = ins.source
    left, _ = TT._extra_x(src, (start, finish))
    d0 = float(src.d_from_tof(start))
    beta = pr.beta0.value + pr.beta1.value / d0 ** 4
    sigma = math.sqrt(pr.sig0.value + pr.sig1.value * d0 ** 2 + pr.sig2.value * d0 ** 4)
    gamma = pr.gam0.value + pr.gam1.value * d0 + pr.gam2.value * d0 ** 2
    assert left == pytest.approx(TT._TAIL_EFOLDS / beta + 6.0 * sigma + 10.0 * gamma)

    # every reflection that can reach start_X, from a grid reaching far below
    x = np.arange(2000.0, finish, 5.0)
    model = compile_tof_model(st, ins, PatternData(
        intensity_basis="density", tof=x.tolist(), intensity=[1.0] * len(x)))
    values = {e.path: e.value for e in ParameterTable(st, ins).entries}
    (pos, a, b, s, g, inten), = model.phase_peaks(0, values)
    pos, inten = np.asarray(pos), np.asarray(inten)
    y_max = float(np.max(np.asarray(model.phase_component(0, values))[x >= start]))

    def missing(extra_left):
        out = pos < start - extra_left
        omega = model.profile(start - pos[out], *(np.asarray(q)[out] for q in (a, b, s, g)))
        return float(np.sum(inten[out] * omega)) / y_max

    written, no_gamma, default = (missing(left), missing(left - 10.0 * gamma),
                                  missing(0.5))
    assert written < 1e-4 < no_gamma < 2e-4
    assert default > 5.0 * no_gamma


def test_the_extra_range_follows_the_windows_tolerance():
    """#1548 round-2 item 4: the writer's tail is the window's own, derived
    from the imported ``forward_tof.TOF_WINDOW_AREA_TOL`` rather than
    respelled, so one retune moves both.  The equality alone would pass a
    respelled ``-log(1e-4)`` too, so the assignment is read as well."""
    import ast
    import inspect

    from rietx.model import forward_tof

    assert TT.TOF_WINDOW_AREA_TOL is forward_tof.TOF_WINDOW_AREA_TOL
    assert TT._TAIL_EFOLDS == forward_tof.TAIL_EFOLDS
    (node,) = [n for n in ast.parse(inspect.getsource(TT)).body
               if isinstance(n, ast.Assign)
               and any(getattr(t, "id", None) == "_TAIL_EFOLDS" for t in n.targets)]
    names = {n.id for n in ast.walk(node.value) if isinstance(n, ast.Name)}
    numbers = [n.value for n in ast.walk(node.value)
               if isinstance(n, ast.Constant) and isinstance(n.value, float)]
    assert "TOF_WINDOW_AREA_TOL" in names and not numbers


@pytest.mark.parametrize("update, needle", [
    (lambda st, ins: (st, ins.model_copy(update={"source": ins.source.model_copy(
        update={"incident_spectrum": IncidentSpectrum(itype=1, coefficients=[Parameter(value=1.0)] * 11)})})),
     "incident spectrum"),
    (lambda st, ins: (st, ins.model_copy(update={"source": ins.source.model_copy(
        update={"profile_tof": ProfileTOF(alpha0=0.1, beta0=0.03)})})), "zero-width"),
    (lambda st, ins: (st, ins.model_copy(update={"background": BackgroundChebyshev(
        coefficients=[Parameter(value=1.0, vary=True), Parameter(value=0.0)])})),
     "one refine flag"),
])
def test_the_writer_refuses_what_it_cannot_state(update, needle):
    st, ins = update(*_model())
    with pytest.raises(ValueError, match=needle):
        TT.from_tof(st, ins, data_file="bank.xye", x_range=(5000.0, 30000.0))


def test_a_refined_macro_argument_the_bank_cannot_carry_is_named(tmp_path):
    """#1548 review, item 5.  ``TOF_PV(@, 50, @, 0.3, t1)`` refines the
    width and the Lorentzian fraction, and the bank's σ and γ coefficients
    are derived from them, with no one declaration whose flag they are; they
    arrive held.  io/CLAUDE.md: a flag the model cannot honour is dropped at
    warning, naming what it costs.  The control holds the same arguments
    with ``!``, and nothing is reported."""
    model, bank = _bank(tmp_path)
    held = dict(bank.held)
    assert held and all(p.startswith("instrument.source.profile_tof.")
                        for p in held)
    assert set(held) <= {f"instrument.source.profile_tof.{k}"
                         for k in ("sig0", "sig1", "sig2", "gam0", "gam1", "gam2")}
    diagnostics = []
    _, ins = TT.to_tof_refinement(model, dataset=0, two_theta_bank_deg=90.0,
                                  diagnostics=diagnostics)
    (d,) = [d for d in diagnostics if d.code == "TOPAS_TOF_FLAG_HELD"]
    assert d.level == "warning" and sorted(d.where) == sorted(held)
    assert "fewer than the file's refinement" in d.message
    for path in held:
        assert not getattr(ins.source.profile_tof, path.rsplit(".", 1)[-1]).vary

    (tmp_path / "held").mkdir()
    model, bank = _bank(tmp_path / "held",
                        phase=_PHASE + _SHAPE.replace("TOF_PV(@, 50, @, 0.3",
                                                      "TOF_PV(!, 50, !, 0.3"))
    assert bank.held == []
    quiet = []
    TT.to_tof_refinement(model, dataset=0, two_theta_bank_deg=90.0,
                         diagnostics=quiet)
    assert "TOPAS_TOF_FLAG_HELD" not in [d.code for d in quiet]


def test_the_held_flag_counts_the_files_refined_names_not_the_coefficients(
        tmp_path):
    """#1548 round-2 item 5.  What the file refines is its names, and what the
    bank holds is its coefficients; on the fixture's ``TOF_PV(@, 50, @, 0.3)``
    both are two, so a message counting coefficients passed by coincidence.
    ``TOF_PV(@fw, 50, !lor, 0.3)`` refines one name that feeds two
    coefficients (σ₁ and γ₁ both follow the FWHM): the built model is one
    free parameter short of the file's, not two, and freeing both
    coefficients is a larger space than the file's one name."""
    model, bank = _bank(tmp_path, phase=_PHASE + _SHAPE.replace(
        "TOF_PV(@, 50, @, 0.3", "TOF_PV(@fw, 50, !lor, 0.3"))
    assert len(bank.held) == 2
    assert {n for _, names in bank.held for n in names} == {"fw"}
    diagnostics = []
    TT.to_tof_refinement(model, dataset=0, two_theta_bank_deg=90.0,
                         diagnostics=diagnostics)
    (d,) = [d for d in diagnostics if d.code == "TOPAS_TOF_FLAG_HELD"]
    assert len(d.where) == 2
    assert "refines 1 name (fw)" in d.message
    assert "1 free parameter fewer" in d.message
    assert "larger space than the file's" in d.suggestion

    # two unnamed refined arguments are two names, not one ``TOF_PV``
    (tmp_path / "unnamed").mkdir()
    model, bank = _bank(tmp_path / "unnamed")
    diagnostics = []
    TT.to_tof_refinement(model, dataset=0, two_theta_bank_deg=90.0,
                         diagnostics=diagnostics)
    (d,) = [d for d in diagnostics if d.code == "TOPAS_TOF_FLAG_HELD"]
    assert "refines 2 names" in d.message
    assert "2 free parameters fewer" in d.message
    assert "larger space" not in d.suggestion
    # round 4 item 3: both arguments feed σ and γ alike, so each is named
    # once and the coefficients are listed bare
    assert d.message.count("TOF_PV's FWHM") == 1
    assert d.message.count("TOF_PV's Lorentzian fraction") == 1
    assert "(sig1, gam1)" in d.message

    # names feeding different coefficients: grouped, each name still once
    (tmp_path / "mixed").mkdir()
    model, bank = _bank(tmp_path / "mixed", phase=_PHASE + _SHAPE.replace(
        "TOF_PV(@, 50, @, 0.3", "TOF_PV(@fw, 50, !lor, 0.3").replace(
        "!a0, 20", "@a0, 20"))
    diagnostics = []
    TT.to_tof_refinement(model, dataset=0, two_theta_bank_deg=90.0,
                         diagnostics=diagnostics)
    (d,) = [d for d in diagnostics if d.code == "TOPAS_TOF_FLAG_HELD"]
    assert "sig1, gam1 from fw; alpha0, alpha1, beta0, beta1 from a0" in d.message
    assert d.message.count(" fw") == 1 and d.message.count(" a0") == 1


# ------------------------------- the number after `;:`, and `existing_prm`

_LAW_SHAPE = ('    peak_type pv pv_lor 0 pv_fwhm = {width};\n'
              '    TOF_Exponential(!a0, 20, !a1, 4, 1, t1, -)\n'
              '    TOF_Exponential(!b0, 2, !b1, 0.5, 4, t1, +)\n')


@pytest.mark.parametrize("head, width", [
    ("", "3 D_spacing"),
    ("local w = 3 D_spacing;: 0\n", "w"),
    ("prm k 3\nlocal w = k D_spacing;: 0.00000\n", "w"),
    ("prm !k 1.5\nexisting_prm k *= 2;\n", "k D_spacing"),
    ("prm w = 1.5 D_spacing;\nexisting_prm w *= 2;\n", "w"),
    ("local w = 1.5 D_spacing;: 0.00000\nlocal u = 2 w;\n", "u"),
    ("local w = 1.5 D_spacing;\nlocal u = 2 w;: 0\n", "u"),
    ("local w = 3 D_spacing;: 4.5\n", "w"),
    # a factor with no space after it
    ("local w = 3D_spacing;: 4.5\n", "w"),
    ("local w = 1.5 D_spacing;: 2.25\nlocal u = 2w;: 4.5\n", "u"),
])
def test_a_law_reads_its_equation_and_its_edits(tmp_path, head, width):
    """The number after an equation is what TOPAS last wrote, and a `: 0` asks
    for it (Technical Reference version 9, § 2.9), so neither is the law's value;
    `existing_prm` edits a parameter (§ 2.11). The law is then read whole, so
    nothing is said of it."""
    diags: list = []
    read_topas_inp(_inp(tmp_path, head + _HEAD + _PHASE + _LAW_SHAPE.format(width=width)),
                   diagnostics=diags)
    assert "TOPAS_VALUE_UNSETTLED" not in [d.code for d in diags]
    _, plain = _bank(tmp_path, phase=_PHASE + _LAW_SHAPE.format(width="3 D_spacing"))
    _, bank = _bank(tmp_path, head=head + _HEAD,
                    phase=_PHASE + _LAW_SHAPE.format(width=width))
    assert {k: v.value for k, v in bank.profile.items()} == pytest.approx(
        {k: v.value for k, v in plain.profile.items()}, rel=1e-12)
    assert plain.profile["sig1"].value > 0 and bank.refused == plain.refused


_WRITTEN = ["", ": 4.5", ": 0"]


@pytest.mark.parametrize("written", _WRITTEN)
@pytest.mark.parametrize("name", ["H", "K", "L", "M", "Th", "Xo"])
def test_a_law_in_another_name_of_the_reflections_is_refused(tmp_path, name, written):
    """TOPAS's own names that change by reflection (Technical Reference version
    9, § 2.18). rietx's law is in d alone, and the number TOPAS wrote after the
    equation is no reflection's width, fraction, rate or position."""
    shape = _LAW_SHAPE.format(width="3 D_spacing")
    pk = "  pk_xo = 10000 D_spacing;\n"
    calibrated = _HEAD.replace(_CAL, pk) + "prm t1 10000\n"
    assert pk in calibrated
    for construct, head, laws in (
            ("pv_fwhm / pv_lor", _HEAD, _LAW_SHAPE.format(width="q")),
            ("pv_fwhm / pv_lor", _HEAD, shape.replace("pv_lor 0", "pv_lor = q;")),
            ("exp_conv_const", _HEAD, shape + "    exp_conv_const = q;\n"),
            ("pk_xo", calibrated.replace(pk, "  pk_xo = q;\n"), shape)):
        _, bank = _bank(tmp_path, head=f"prm q = 0.1 {name};{written}\n" + head,
                        phase=_PHASE + laws)
        assert (f"`{name}` changes from one reflection to the next"
                in dict(bank.refused)[construct])


@pytest.mark.parametrize("written", _WRITTEN)
@pytest.mark.parametrize("edit", [
    lambda s, w: s.replace("@, 50", f"@, = 30 D_spacing;{w}"),
    lambda s, w: s.replace("@, 50", f"@, = 30 M;{w}"),
    lambda s, w: s.replace("@, 0.3", f"@, = q;{w}"),
    lambda s, w: s.replace("0.3, t1", "0.3, q"),
    lambda s, w: s.replace("!a1, 4", f"!a1, = 2q;{w}"),
    lambda s, w: s.replace("1, t1, -", "q, t1, -"),
])
def test_a_macro_argument_that_is_a_law_is_refused(tmp_path, edit, written):
    """A macro's argument is one number here, so one that changes by reflection
    is refused, whatever number TOPAS wrote after it."""
    prm = f"prm q = 0.1 D_spacing;{written}\n"
    _, bank = _bank(tmp_path, head=prm + _HEAD, phase=_PHASE + edit(_SHAPE, written))
    (why, *_) = [w for c, w in bank.refused if c in ("TOF_PV", "TOF_Exponential")]
    assert "which changes from one reflection to the next" in why
    assert "One number in its place is another model" in why
    assert "The 0 after an equation" not in why or written == ": 0"


@pytest.mark.parametrize("one", ["local q 3", "local q = 2 k; local k 1"])
@pytest.mark.parametrize("between", ["", _HEAD])
@pytest.mark.parametrize("order", [1, -1])
def test_a_macro_argument_over_a_local_that_is_a_law_here_is_refused(
        tmp_path, one, between, order):
    """The name is a number in the other phase or dataset, and a law in this one."""
    width = _SHAPE.replace("@, 50", "@, = 10 q;: 45")
    texts = [_PHASE + f"    {q}\n" + width for q in (one, "local q = 3 D_spacing;")[::order]]
    banks = read_topas_inp(_inp(tmp_path, _HEAD + between.join(texts))).tof_banks
    bank = banks[1 if between and order == 1 else 0]
    assert "it takes D_spacing, which changes" in dict(bank.refused)["TOF_PV"]
    if between:
        assert banks[0 if order == 1 else 1].refused == []


def test_the_rewrite_a_refused_tof_pv_offers_reads_as_that_law(tmp_path):
    _, bank = _bank(tmp_path, phase=_PHASE + _SHAPE.replace("@, 50", "@, = 30 D_spacing;: 45"))
    offered = re.search(r"without the macro is `([^`]*)`", dict(bank.refused)["TOF_PV"])[1]
    _, again = _bank(tmp_path, phase=_PHASE + offered + "\n"
                     + _LAW_SHAPE.split("\n", 1)[1])
    assert again.refused == []
    assert again.sources["widths"] == "pv_fwhm/pv_lor"
    # and a fraction of zero, where the peak is rietx's own
    _, bank = _bank(tmp_path, phase=_PHASE + _SHAPE.replace(
        "@, 50", "@, = 30 D_spacing;: 45").replace("@, 0.3", "@, 0"))
    offered = re.search(r"without the macro is `([^`]*)`", dict(bank.refused)["TOF_PV"])[1]
    _, again = _bank(tmp_path, phase=_PHASE + offered + "\n"
                     + _LAW_SHAPE.split("\n", 1)[1])
    # σ = FWHM/2.3548 and FWHM = 1e-5 · 30 d · 10000 · d, so σ² = σ₂ d⁴
    assert again.refused == []
    assert again.profile["sig2"].value == pytest.approx(3.0 ** 2 / (8 * np.log(2)), rel=1e-6)


@pytest.mark.parametrize("named, law, printed", [
    ("str_hkl_angle ang 1 0 0", "3 + 2 Cos(ang)^2", "4.5"),
    ("spherical_harmonics_hkl sh", "3 sh", "4.5"),
    ("", "3 Multiplicities_Sum(If(L == 0, 1, 2))", "4.5"),
])
def test_a_law_of_a_name_the_file_gives_the_reflections_is_refused(
        tmp_path, named, law, printed):
    for shape in (_LAW_SHAPE.format(width="w"),
                  _SHAPE.replace("@, 50", f"@, = {law};: {printed}")):
        _, bank = _bank(tmp_path, phase=_PHASE + f"    {named}\n    local w = {law};"
                                         f": {printed}\n" + shape)
        (why, *_) = [w for c, w in bank.refused if c in ("TOF_PV", "pv_fwhm / pv_lor")]
        assert "One number" in why and "is another model" in why


@pytest.mark.parametrize("macros, shape", [
    ("macro D { D_spacing }\nprm w = 3 D;: 4.5\n", _LAW_SHAPE.format(width="w")),
    ("prm w = 1.5 q;: 4.5\n", _LAW_SHAPE.format(width="w").replace(
        "pv_lor 0", "pv_lor 0 exp_conv_const q = 2 D_spacing;: 3")),
])
def test_a_law_reached_through_a_macro_or_a_keywords_name_reads(tmp_path, macros, shape):
    _, plain = _bank(tmp_path, phase=_PHASE + _LAW_SHAPE.format(width="3 D_spacing"))
    _, bank = _bank(tmp_path, head=macros + _HEAD, phase=_PHASE + shape)
    assert bank.profile["sig1"].value == pytest.approx(plain.profile["sig1"].value, rel=1e-12)


@pytest.mark.parametrize("macros, width", [
    ("macro Q { 3 D_spacing }\n", "Q^2"),
    ("macro Q { D_spacing }\nmacro Q { D_spacing }\n", "3 Q"),
    ("#ifdef HR\nmacro Q { D_spacing }\n#else\nmacro Q { Xo }\n#endif\n", "3 Q"),
])
def test_no_law_is_read_through_a_macro_that_may_expand_otherwise(tmp_path, macros, width):
    """TOPAS puts the text in place, so `Q^2` is `3 D_spacing^2` and not 9 d²."""
    for law in (width, "w"):
        _, bank = _bank(tmp_path, head=f"{macros}prm w = {width};: 4.5\n" + _HEAD,
                        phase=_PHASE + _LAW_SHAPE.format(width=law))
        assert "does not read" in dict(bank.refused)["pv_fwhm / pv_lor"]


def test_the_rewrite_offered_keeps_the_fractions_flag(tmp_path):
    for lor, kept in (("@, 0.3", "pv_lor @ 0.3`"), ("eta, 0.3", "pv_lor eta 0.3`"),
                      ("!eta, 0.3", "pv_lor 0.3`"), (", 0.3", "pv_lor 0.3`")):
        _, bank = _bank(tmp_path, phase=_PHASE + _SHAPE.replace(
            "@, 50", ", = 30 D_spacing;: 45").replace("@, 0.3", lor))
        assert kept in dict(bank.refused)["TOF_PV"]


def test_a_macro_argument_that_is_one_number_keeps_its_equation(tmp_path):
    _, plain = _bank(tmp_path)
    _, bank = _bank(tmp_path, head="prm !k 5\n" + _HEAD,
                    phase=_PHASE + _SHAPE.replace("@, 50", "@, = 10k;: 49"))
    assert bank.refused == [] and bank.profile["sig1"].value > 0
    assert bank.profile["sig1"].value == plain.profile["sig1"].value


@pytest.mark.parametrize("first, second, refused", [
    ("w = 3 D_spacing;", "w = 6 D_spacing;", True),
    ("w = 3 D_spacing;: 4.5", "w = 6 D_spacing;: 9", True),
    ("w 4.5", "w = 3 D_spacing;: 4.5", True),
    ("w = 3 D_spacing;: 4.5", "w 4.5", True),
    ("k 3 local w = k D_spacing;", "k 6 local w = k D_spacing;", True),
    ("k 3 local w = 3 D_spacing; prm u = 2 k;", "k 6 local w = 6 D_spacing;", True),
    ("k 3 local w = k D_spacing;: 3 prm u = 2 k;", "k 6 local w = k D_spacing;: 6", True),
    ("w = 3 D_spacing;: 4.5", "w = 3D_spacing;", False),
    ("k 3 local w = k D_spacing;", "k 1.5 local w = 2 k D_spacing;", False),
])
def test_a_phases_own_local_is_read_for_that_phase(tmp_path, first, second, refused):
    """A `local` belongs to its phase (§ 2.7). Phases that state the same law
    under one name read it; phases that differ are refused, and neither is in
    doubt."""
    diags: list = []
    model = read_topas_inp(_inp(tmp_path, _HEAD + "".join(
        _PHASE + f"    local {one}\n" + _LAW_SHAPE.format(width="w")
        for one in (first, second))), diagnostics=diags)
    bank = model.tof_banks[0]
    assert [c for c, _ in bank.refused] == ["per-phase profile"] * refused
    assert "TOPAS_VALUE_UNSETTLED" not in [d.code for d in diags]
    if not refused:
        _, plain = _bank(tmp_path, phase=_PHASE + _LAW_SHAPE.format(width="3 D_spacing"))
        assert bank.profile["sig1"].value == pytest.approx(
            plain.profile["sig1"].value, rel=1e-12)


_K_LAW = _PHASE + _LAW_SHAPE.format(width="k D_spacing")
_BY_MACRO = "macro Init { prm !k 3 }\n"
_HKL = '  hkl_Is\n    phase_name "Q"\n    a 3.0 b 3.0 c 3.0 al 90 be 90 ga 90\n'
_TWICE = "    existing_prm k *= 2;\n"


@pytest.mark.parametrize("text, width, refused", [
    # an edit acts wherever it stands: after both phases, in one, in a third
    (_HEAD + "  local k 3\n" + _K_LAW * 2 + _HKL + _TWICE, 6, False),
    (_BY_MACRO + _HEAD + "  Init\n" + _K_LAW * 2 + _HKL + _TWICE, 6, False),
    (_BY_MACRO + _HEAD + "  Init\n" + _K_LAW + _TWICE
     + _PHASE + _LAW_SHAPE.format(width="0.5 k D_spacing"), 6, True),
    # a `prm` of a macro is the file's, whichever block calls it
    (_BY_MACRO + _HEAD + _PHASE + "    Init\n" + _LAW_SHAPE.format(width="k D_spacing")
     + _K_LAW, 3, False),
    (_BY_MACRO + _HEAD + _K_LAW * 2 + "    Init\n", 3, False),
    (_BY_MACRO + _HEAD + _HKL + "    Init\n" + _K_LAW * 2, 3, False),
    # and a `local` of one is its phase's
    ("macro A { local k 3 }\nmacro B { local k 6 }\n" + _HEAD + "".join(
        _PHASE + f"    {m}\n" + _LAW_SHAPE.format(width="k D_spacing") for m in "AB"),
     3, True),
])
@pytest.mark.parametrize("another", ["", _HEAD + "  local k 5\n" + _K_LAW])
def test_the_phases_of_a_dataset_share_all_but_their_locals(
        tmp_path, text, width, refused, another):
    diags: list = []
    bank = read_topas_inp(_inp(tmp_path, text + another), diagnostics=diags).tof_banks[0]
    _, plain = _bank(tmp_path, phase=_PHASE + _LAW_SHAPE.format(width=f"{width} D_spacing"))
    assert [c for c, _ in bank.refused] == ["per-phase profile"] * refused
    assert bank.profile["sig1"].value == pytest.approx(plain.profile["sig1"].value, rel=1e-12)


def test_a_local_with_no_name_renames_no_number_of_its_phase(tmp_path):
    """The `prm` of the second phase is the dataset's, and its 3 stays a 3 though
    a `local` beside it gives a value and no name."""
    _, plain = _bank(tmp_path, phase=_K_LAW.replace("k D_", "3 D_") * 2)
    bank = read_topas_inp(_inp(
        tmp_path, _HEAD + "  local k 5\n" + _K_LAW + _HEAD + _K_LAW + _PHASE
        + "    local 5\n    prm !k 3\n" + _LAW_SHAPE.format(width="k D_spacing")
    )).tof_banks[1]
    assert bank.refused == []
    assert bank.profile["sig1"].value == plain.profile["sig1"].value


def test_a_phases_edit_of_its_own_local_reaches_no_other_phase(tmp_path):
    _, plain = _bank(tmp_path, phase=_K_LAW.replace("k D_", "3 D_"))
    _, bank = _bank(tmp_path, phase=_PHASE + "    local k 3\n" + _LAW_SHAPE.format(
        width="k D_spacing") + _PHASE + "    local k 1.5\n" + _TWICE
        + _LAW_SHAPE.format(width="k D_spacing"))
    assert bank.refused == []
    assert bank.profile["sig1"].value == plain.profile["sig1"].value


@pytest.mark.parametrize("text, width", [
    # the dataset's own equations keep its own `local`, whatever a phase states
    (_HEAD + "  local k 3 prm w = k D_spacing;\n" + _PHASE + "    local k 6\n"
     + _LAW_SHAPE.format(width="w"), 3),
    # and a phase's `prm` its phase's, in every phase that takes the `prm`
    (_HEAD + _PHASE + "    local !k 3 prm !w = 2 k;: 6\n"
     + _LAW_SHAPE.format(width="w D_spacing") + _PHASE + "    local !k 6\n"
     + _LAW_SHAPE.format(width="w D_spacing"), 6),
    # a macro of a `prm` law is that law
    ("macro W { w }\nprm w = 3 D_spacing;\nprm z = 2 W;: 4.5\n" + _HEAD + _PHASE
     + _LAW_SHAPE.format(width="z"), 6),
])
def test_an_equation_keeps_the_local_of_its_own_level(tmp_path, text, width):
    bank = read_topas_inp(_inp(tmp_path, text), diagnostics=[]).tof_banks[0]
    _, plain = _bank(tmp_path, phase=_PHASE + _LAW_SHAPE.format(width=f"{width} D_spacing"))
    assert bank.refused == []
    assert bank.profile["sig1"].value == pytest.approx(plain.profile["sig1"].value, rel=1e-12)


@pytest.mark.parametrize("edits", [("", _TWICE), (_TWICE, ""), (_TWICE, _TWICE)])
def test_a_datasets_edit_of_its_own_local_reaches_no_other_dataset(tmp_path, edits):
    """A `local` is its dataset's (§ 2.7), and so is what an `existing_prm`
    there makes of it."""
    model = read_topas_inp(_inp(tmp_path, "".join(
        _HEAD + _PHASE + "    local k 3\n" + edit + _LAW_SHAPE.format(width="k D_spacing")
        for edit in edits)))
    for k, edit in enumerate(edits):
        _, plain = _bank(tmp_path, phase=_PHASE + _LAW_SHAPE.format(
            width=f"{6 if edit else 3} D_spacing"))
        assert model.tof_banks[k].profile["sig1"].value == plain.profile["sig1"].value


@pytest.mark.parametrize("local, named", [
    ("local s = If(1, 3, 4);", "s is declared as 's = If(1, 3, 4);'"),
    ("local s 3 existing_prm s *= Foo(2);", "`existing_prm s *= Foo(2);` holds"),
])
def test_a_message_gives_a_phases_local_the_name_the_file_does(tmp_path, local, named):
    diags: list = []
    bank = read_topas_inp(_inp(tmp_path, _HEAD + _PHASE + _LAW_SHAPE.format(
        width="w D_spacing") + _PHASE + f"    {local}\n    prm w = 3 s;\n"
        + _LAW_SHAPE.format(width="w D_spacing")), diagnostics=diags).tof_banks[0]
    said = [w for _, w in bank.refused] + [
        d.message for d in diags if d.code == "TOPAS_VALUE_UNSETTLED"]
    assert len(said) == 1 and named in said[0]
    assert "of_phase" not in said[0]


@pytest.mark.parametrize("macro, width, printed", [
    ("D_(n) { n D_spacing }", "D_(3)", "4.5"),
    ("Q(n) { n Xo / 10000 }", "2 Q(3)", "9"),
])
def test_a_macro_with_arguments_that_holds_a_law_gives_no_number(
        tmp_path, macro, width, printed):
    """Its text is not opened here, and the number TOPAS wrote is one
    reflection's."""
    _, bank = _bank(tmp_path, head=f"macro {macro}\nprm w = {width};: {printed}\n" + _HEAD,
                    phase=_PHASE + _LAW_SHAPE.format(width="w"))
    assert [c for c, _ in bank.refused] == ["pv_fwhm / pv_lor"]


@pytest.mark.parametrize("macro, stated, width", [
    ("M(v) { v }", "", "3 M"), ("Xo(v) { 2 v }", "", "Xo / 10000"),
    ("ang(v) { 2 v }", "    str_hkl_angle ang 1 0 0\n", "3 + 2 Cos(ang)^2"),
    ("q(v) { 2 v }", "    exp_conv_const q = 2 D_spacing;\n", "q"),
])
def test_a_macro_with_arguments_hides_no_reflections_name(tmp_path, macro, stated, width):
    """It is called with a parenthesis, and the name alone is what it was."""
    _, bank = _bank(tmp_path, head=f"macro {macro}\nprm w = {width};: 4.5\n" + _HEAD,
                    phase=_PHASE + stated + _LAW_SHAPE.format(width="w"))
    assert "pv_fwhm / pv_lor" in dict(bank.refused)
    _, bank = _bank(tmp_path, head=f"macro {macro}\n" + _HEAD, phase=_PHASE + stated
                    + _SHAPE.replace("@, 50", f"@, = {width};: 50"))
    assert "TOF_PV" in dict(bank.refused)


@pytest.mark.parametrize("macros, stated, width, printed", [
    ("macro M(v) { 5 v }\n", "", "M(3)", "15"),
    ("macro M { 5 }\nmacro M(v) { 5 v }\n", "", "3 M", "15"),
    ("macro M(v) { 5 v }\nmacro M { 5 }\n", "", "3 M", "15"),
    ("macro q(n) { n D_spacing }\n", "    pv_lor q = 0;\n", "q(3)", None),
    ("macro q(n) { n D_spacing }\n", "    pv_lor 0 prm !q 5\n", "q(3)", None),
    ("macro q(n) { n D_spacing }\n", "    pv_lor 0 prm !q 5\n", "3 q", "15"),
    ("macro M(n) { n D_spacing }\nmacro M(n, m) { n m }\n", "", "M(3)", None),
    ("macro M(n, m) { n m }\nmacro M(n) { n D_spacing }\n", "", "M(3)", None),
])
def test_a_macros_call_is_told_from_the_name_alone(
        tmp_path, macros, stated, width, printed):
    """`M(3)` is the macro with arguments, and `M` the one without, a parameter
    or TOPAS's own."""
    laws = _LAW_SHAPE.format(width="w")
    if "pv_lor" in stated:
        laws = laws.replace("pv_lor 0", "")
    text = f"prm w = {width};: 15\n"
    _, bank = _bank(tmp_path, head=macros + _HEAD, phase=_PHASE + stated + "    " + text + laws)
    if printed is None:
        assert [c for c, _ in bank.refused] == ["pv_fwhm / pv_lor"]
        return
    _, plain = _bank(tmp_path, phase=_PHASE + _LAW_SHAPE.format(width=printed))
    assert bank.refused == [] and bank.profile["sig0"].value == plain.profile["sig0"].value


def test_a_macro_argument_calls_the_macro_and_not_the_law_of_its_name(tmp_path):
    _, plain = _bank(tmp_path, phase=_PHASE + _SHAPE.replace("@, 50", "@, 15"))
    _, bank = _bank(tmp_path, head="macro q(v) { 5 v }\nprm !q = 5 D_spacing;\n" + _HEAD,
                    phase=_PHASE + _SHAPE.replace("@, 50", "@, = q(3);: 15"))
    assert bank.refused == [] and bank.profile == plain.profile


@pytest.mark.parametrize("body", ["v D_spacing", "5 v"])
def test_a_width_that_calls_a_macro_is_not_the_parameter_of_its_name(tmp_path, body):
    """`pv_fwhm = q(3);` was 3 times the parameter `q`."""
    _, bank = _bank(tmp_path, head=f"macro q(v) {{ {body} }}\nprm !q 5\n" + _HEAD,
                    phase=_PHASE + "    peak_type pv\n    pv_fwhm = q(3);: 15\n    pv_lor 0\n")
    assert "`q(…)` is a macro with arguments" in str(bank.refused)
    assert "sig0" not in bank.profile and "sig1" not in bank.profile


@pytest.mark.parametrize("body, declared", [
    ("v D_spacing", "prm w = q(3);"),
    ("v D_spacing", "prm w = q(3);: 15"),
    ("5 v", "prm s = 3 D_spacing; prm w = q(3) s;: 15"),
    ("5 v", "prm s = 3 D_spacing;: 4.5 prm w = q(3) s;: 15"),
])
def test_a_refused_call_that_changes_by_reflection_does_not_ask_for_a_number(
        tmp_path, body, declared):
    _, bank = _bank(tmp_path, head=f"macro q(v) {{ {body} }}\n" + _HEAD,
                    phase=_PHASE + f"    {declared}\n    peak_type pv\n"
                                   "    pv_fwhm = w;\n    pv_lor 0\n")
    assert "One number there is another model" in str(bank.refused)


def test_a_datasets_range_takes_no_phases_local(tmp_path):
    """`k` in the dataset's head is the file's `prm`, edited in another dataset."""
    bank = read_topas_inp(_inp(
        tmp_path, "prm k 3\n" + _HEAD.replace("start_X 5000", "start_X = 1000 k;")
        + _PHASE + "    local k 3\n" + _LAW_SHAPE.format(width="3 D_spacing")
        + _HEAD + "  existing_prm k *= 2;\n" + _PHASE + _SHAPE)).tof_banks[0]
    assert bank.start_x == 6000.0


def test_a_macro_named_like_a_reflections_variable_is_its_text(tmp_path):
    _, plain = _bank(tmp_path, phase=_PHASE + _LAW_SHAPE.format(width="15"))
    _, bank = _bank(tmp_path, head="macro M { 5 }\nprm w = 3 M;: 15\n" + _HEAD,
                    phase=_PHASE + _LAW_SHAPE.format(width="w"))
    assert bank.refused == [] and bank.profile["sig0"].value == plain.profile["sig0"].value
    _, plain = _bank(tmp_path)
    _, bank = _bank(tmp_path, head="macro M { 2 }\n" + _HEAD,
                    phase=_PHASE + _SHAPE.replace("@, 50", "@, = 25 M;: 50"))
    assert bank.refused == []
    assert bank.profile["sig1"].value == plain.profile["sig1"].value
    # with no number to read, the reason is not that it changes by reflection
    for text, width in (("prm w = 3 M;\n", "w"), ("", "3 M")):
        _, bank = _bank(tmp_path, head="macro M { 5 }\n" + text + _HEAD,
                        phase=_PHASE + _LAW_SHAPE.format(width=width))
        (why,) = [w for _, w in bank.refused]
        assert "one reflection to the next" not in why


@pytest.mark.parametrize("name", ["bank.xdd", "xdd.xy", "run-xdd.xy", "xdd/bank.xy"])
def test_a_data_file_named_xdd_is_no_second_dataset(tmp_path, name):
    _, bank = _bank(tmp_path, head=_HEAD.replace('"bank.xye"', name).replace(
        "  start_X 5000 finish_X 30000\n", ""), phase=_PHASE + _LAW_SHAPE.format(
        width="3 Exp(Ln(D_spacing))") + "for xdds 1 to 1 { start_X 5000 finish_X 30000 }\n")
    assert (bank.start_x, bank.finish_x) == (5000.0, 30000.0) and bank.refused == []


def test_a_law_stated_by_the_dataset_and_again_by_its_phase_is_said(tmp_path):
    diags: list = []
    read_topas_inp(_inp(tmp_path, _HEAD + "  local w = 3 D_spacing;\n" + _PHASE
                        + "    local w = 6 D_spacing;\n" + _LAW_SHAPE.format(width="w")),
                   diagnostics=diags)
    (one,) = [d for d in diags if d.code == "TOPAS_VALUE_UNSETTLED"]
    assert "read with `= 3 D_spacing;`, a law no one number stands for" in one.message


@pytest.mark.parametrize("opened", [
    '  str\n    phase_name "P" {card}\n    space_group "P m -3 m"\n',
    '  str\n    phase_name "P"\n    space_group "P m -3 m" {card}\n',
    '  STR(Pm-3m, "P") {card}\n'])
def test_a_card_after_a_quoted_name_is_still_read(tmp_path, opened):
    """The card stands on the line of the name or the space group."""
    rest = _PHASE.split('"P m -3 m"\n')[1]
    width, others = _SHAPE.split("\n", 1)
    _, plain = _bank(tmp_path)
    _, bank = _bank(tmp_path, phase=opened.format(card=width.strip()) + rest + others)
    assert bank.refused == plain.refused == [] and bank.profile == plain.profile
    _, bank = _bank(tmp_path, phase=opened.format(card="lor_fwhm 0.2") + rest + _SHAPE)
    assert [c for c, _ in bank.refused] == ["lor_fwhm"]


def test_a_name_in_a_law_is_never_a_keyword(tmp_path):
    """A parameter may be spelled like any keyword the bank's reader looks for,
    those it refuses included."""
    from rietx.io.projects import topas_tof

    def read(name):
        return _bank(tmp_path, head=f"prm {name} 1.5\n" + _HEAD, phase=_PHASE
                     + _LAW_SHAPE.format(width=f"2 {name} 1 D_spacing"))[1]

    plain = read("k")
    assert plain.profile["sig1"].value > 0
    for name in (*topas_tof._UNCARRIED_SHAPE, *topas_tof._UNCARRIED_MODEL, "start_X",
                 "finish_X", "extra_X_left", "extra_X_right", "pv_fwhm", "pv_lor",
                 "bkg", "la", "lo", "lh", "lg", "stack"):
        bank = read(name)
        assert bank.refused == plain.refused, name
        assert ({k: v.value for k, v in bank.profile.items()}
                == {k: v.value for k, v in plain.profile.items()}), name


@pytest.mark.parametrize("prm, shape", [
    ("prm !k 3\nif Prm_There(k) { existing_prm k = 4; }\n",
     _LAW_SHAPE.format(width="k D_spacing")),
    ("prm !k 20\nif Prm_There(k) { existing_prm k = 4; }\n",
     _SHAPE.replace("!a0, 20", "!a0, = k;")),
    # a macro argument that names the parameter, with no equation to read
    ("prm !k 10000\nif Prm_There(k) { existing_prm k = 4; }\n",
     _SHAPE.replace("1, t1, -", "1, k, -")),
    ("prm !k 1\nif Prm_There(k) { existing_prm k = 4; }\n",
     _SHAPE.replace("1, t1, -", "k, t1, -")),
    ("prm !k 5000\nif Prm_There(k) { existing_prm k = 4; }\n",
     "    start_X = k;\n" + _SHAPE),
])
def test_a_law_over_an_edit_not_applied_says_so(tmp_path, prm, shape):
    diags: list = []
    read_topas_inp(_inp(tmp_path, prm + _HEAD + _PHASE + shape), diagnostics=diags)
    (one,) = [d for d in diags if d.code == "TOPAS_VALUE_UNSETTLED"]
    assert "existing_prm k = 4;" in one.message and "was read as" in one.message


def _two_banks(tmp_path, head, first, second):
    """``alpha0`` of two datasets whose leading exponential takes ``= q;``, and
    what the reader could not settle."""
    shape = _LAW_SHAPE.format(width="3 D_spacing").replace("!a0, 20", "!a0, = q;")
    diags: list = []
    model = read_topas_inp(_inp(tmp_path, head + "".join(
        _HEAD + f"\n{prms}\n" + _PHASE + shape for prms in (first, second))),
        diagnostics=diags)
    return ([bank.profile["alpha0"].value for bank in model.tof_banks.values()],
            [d for d in diags if d.code == "TOPAS_VALUE_UNSETTLED"])


@pytest.mark.parametrize("head, first, second, values", [
    # each dataset's own `local`, over a parameter of the file
    ("prm !k 2\n", "local !q = 10 k;: 0", "local !q = 5 k;: 0", (20, 10)),
    ("prm !k 2\n", "local !q = 10 k;", "local !q = 5 k;\nexisting_prm q += k;", (20, 12)),
    # one parameter of the file, edited in the dataset after its own
    ("", "prm !q 20", "existing_prm q = 10;", (10, 10)),
])
def test_a_dataset_reads_the_files_parameters_and_edits(
        tmp_path, head, first, second, values):
    got, said = _two_banks(tmp_path, head, first, second)
    want, _ = _two_banks(tmp_path, "", *(f"local !q {v}" for v in values))
    assert got == pytest.approx(want, rel=1e-12) and want[0] > 0
    assert said == []


def test_a_request_is_not_answered_with_another_datasets_number(tmp_path):
    """The second dataset's own `local` has no value, so its bank is refused and
    is not read with the first dataset's 20."""
    shape = _LAW_SHAPE.format(width="3 D_spacing").replace("!a0, 20", "!a0, = q;")
    model = read_topas_inp(_inp(tmp_path, "prm k 2\n" + "".join(
        _HEAD + f"\nlocal !q {q}\n" + _PHASE + shape
        for q in ("20", "= If(k > 1, 3, 2);: 0"))))
    first, second = model.tof_banks.values()
    assert first.refused == [] and first.profile["alpha0"].value > 0
    assert "it calls If, " in dict(second.refused)["TOF_Exponential"]


@pytest.mark.parametrize("written", ["", ": 0"])
def test_a_datasets_own_law_is_not_in_doubt(tmp_path, written):
    """`w` is a number in one dataset and a law in the next, and each dataset
    reads its own, so nothing is said of it."""
    diags: list = []
    model = read_topas_inp(_inp(tmp_path, "".join(
        _HEAD + f"\nlocal !w {w}\n" + _PHASE + _LAW_SHAPE.format(width="w")
        for w in ("5", f"= 3 D_spacing;{written}"))), diagnostics=diags)
    assert "TOPAS_VALUE_UNSETTLED" not in [d.code for d in diags]
    _, plain = _bank(tmp_path, phase=_PHASE + _LAW_SHAPE.format(width="3 D_spacing"))
    second = list(model.tof_banks.values())[1]
    assert second.refused == []
    assert second.profile["sig1"].value == plain.profile["sig1"].value


_ZERO_IS_NO_VALUE = "The 0 after an equation asks TOPAS to write the value there, so it is no value."


@pytest.mark.parametrize("construct, edit", [
    ("TOF_x_axis_calibration", lambda s, eq: s.replace("!t0, 7.5", f"!t0, = {eq}")),
    ("TOF_PV", lambda s, eq: s.replace("@, 50", f"@, = {eq}")),
    ("TOF_Exponential", lambda s, eq: s.replace("!a1, 4", f"!a1, = {eq}")),
    ("TOF_Exponential", lambda s, eq: "prm q = " + eq + "\n" + s.replace(
        "1, t1, -", "q, t1, -")),
    ("TOF_Exponential", lambda s, eq: "prm q = " + eq + "\n" + s.replace(
        "1, t1, -", "1, q, -")),
    ("TOF_PV", lambda s, eq: "prm q = " + eq + "\n" + s.replace("0.3, t1", "0.3, q")),
])
def test_a_request_the_reader_cannot_answer_refuses_the_bank(tmp_path, construct, edit):
    """Yue, 2026-12-24: "Topas: refuse. Let the user remove/refactor it
    themselves". It read as 0 with a warning, and the bank is now refused with
    the text it has where nothing stands after the equation."""
    refused = {}
    for written in ("", ": 0"):
        diags: list = []
        text = "prm k 2\n" + edit(_HEAD + _PHASE + _SHAPE, f"If(k > 1, 3, 2);{written}")
        model = read_topas_inp(_inp(tmp_path, text), diagnostics=diags)
        assert "TOPAS_VALUE_UNSETTLED" not in [d.code for d in diags]
        assert model.phases[0].cell["a"] == 4.0
        with pytest.raises(TopasInpError) as err:
            TT.to_tof_refinement(model, dataset=0, two_theta_bank_deg=90.0)
        refused[written] = str(err.value)
        why = dict(model.tof_banks[0].refused)[construct]
        assert f"= If(k > 1, 3, 2);{written}" in why and "it calls If, " in why
        assert why.endswith("Write the value as a number in place of the "
                            "equation, or remove the equation.")
    assert _ZERO_IS_NO_VALUE in refused[": 0"]
    assert refused[""] == refused[": 0"].replace(
        " " + _ZERO_IS_NO_VALUE, "").replace(";: 0", ";")


@pytest.mark.parametrize("written", ["", ": 0"])
def test_a_law_over_a_parameter_with_no_value_refuses_the_bank(tmp_path, written):
    """The refusal quotes the law, and the declaration that stopped it whether
    the dataset or the file holds it."""
    prms = f"prm k 2\nprm q = If(k > 1, 3, 2);{written}\n"
    shape = _PHASE + _LAW_SHAPE.format(width="q D_spacing")
    for head, phase in ((prms + _HEAD, shape), (_HEAD + prms, shape)):
        _, bank = _bank(tmp_path, head=head, phase=phase)
        why = dict(bank.refused)["pv_fwhm / pv_lor"]
        assert why.startswith(f"`= q D_spacing;` does not read. 'q' does not resolve: q "
                              f"is declared as 'q = If(k > 1, 3, 2);{written}', and it calls If, ")
        assert why.endswith("or remove the equation.")
        assert (_ZERO_IS_NO_VALUE in why) is bool(written)


def test_a_law_this_reader_does_not_evaluate_is_quoted(tmp_path):
    _, bank = _bank(tmp_path, phase=_PHASE + _LAW_SHAPE.format(
        width="If(D_spacing > 1, 3, 2)"))
    why = dict(bank.refused)["pv_fwhm / pv_lor"]
    assert "`= If(D_spacing > 1, 3, 2);` does not read: " in why
    assert why.endswith("Write an equation in `D_spacing` this reader evaluates in its place. "
                        "One number there is another model, so write one only if that is meant")


@pytest.mark.parametrize("written", ["", ": 0"])
def test_a_range_end_with_no_value_is_not_known(tmp_path, written):
    """`start_X` only bounds where a law is judged, so it refuses nothing."""
    model, bank = _bank(tmp_path, head=f"prm k 2\nprm q = If(k > 1, 3, 2);{written}\n"
                        + _HEAD.replace("start_X 5000", "start_X = q;"))
    assert bank.start_x is None and bank.finish_x == 30000 and bank.refused == []
