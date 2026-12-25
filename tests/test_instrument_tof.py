"""The TOF instrument-parameter readers, on synthetic files written column by
column from the GSAS Technical Manual's FORTRAN formats (p. 221-223).

Every fixture is built here by :func:`rec`, which places each field in the
columns its format gives, so a test reads as the record layout it pins.
"""

from __future__ import annotations

import re

import pytest

from rietx import read_gsas2_instprm
from rietx.io.instrument_tof import read_gsas_tof_iparm
from rietx.schemas.instrument import ProfileTOF


def fixed_default_profile() -> ProfileTOF:
    """An all-zero profile as a reader returns it, every term fixed (WP-2341, Q3)."""
    profile = ProfileTOF()
    for name in ProfileTOF.model_fields:
        getattr(profile, name).vary = False
    return profile


def rec(key: str, *fields: tuple[int, str]) -> str:
    """An 80-column record: the 12-character key, then (start column, text)."""
    line = list(key.ljust(12)[:12].ljust(80))
    for col, text in fields:
        for k, ch in enumerate(text):
            line[col - 1 + k] = ch
    return "".join(line).rstrip()


def f10(x: float) -> str:
    return f"{x:10.4f}"


def e15(x: float) -> str:
    return f"{x:15.6E}"


def e15_block(key: str, values) -> str:
    return rec(key, *((13 + 15 * k, e15(v)) for k, v in enumerate(values)))


def icons(bank: int, difc: float, difa: float, zero: float, tail: str = "") -> str:
    fields = [(13, f10(difc)), (23, f10(difa)), (33, f10(zero))]
    if tail:
        fields.append((53, tail))
    return rec(f"INS {bank:2d} ICONS", *fields)


def bnkpar(bank: int, dist: float, ttheta: float) -> str:
    return rec(f"INS {bank:2d}BNKPAR", (13, f10(dist)), (23, f10(ttheta)))


def prcf(bank: int, n: int, ptyp: int, coeffs, ctof: float = 0.01, ncof=None) -> list[str]:
    ncof = len(coeffs) if ncof is None else ncof
    out = [rec(f"INS {bank:2d}PRCF{n} ", (13, f"{ptyp:5d}"), (18, f"{ncof:5d}"),
               (23, f"{ctof:10.5f}"))]
    for c in range(0, len(coeffs), 4):
        out.append(e15_block(f"INS {bank:2d}PRCF{n}{c // 4 + 1}", coeffs[c:c + 4]))
    return out


TYPE1 = [0.005, 0.123456, 0.0345678, 0.0123457, 7.0, 234.567, 11.0] + [0.0] * 5
TYPE3 = [0.45, 0.055, 0.003, 1.0, 300.0, 2.0, 0.5, 1.5, 0.25] + [0.0] * 12


def iparm(*bank_records: list[str], nbank: int | None = None, htype="PNTR") -> str:
    nbank = len(bank_records) if nbank is None else nbank
    lines = [rec("INS   BANK  ", (13, f"{nbank:5d}")), rec("INS   HTYPE ", (15, htype))]
    for block in bank_records:
        lines.extend(block)
    return "\n".join(lines) + "\n"


def bank(b=1, profile=None, extra=(), spectrum=()):
    lines = [icons(b, 5123.45, -1.23, -12.34), bnkpar(b, 2.5, 61.2)]
    lines += list(spectrum)
    lines += prcf(b, 1, 3, TYPE3) if profile is None else list(profile)
    return lines + list(extra)


def spectrum_records(b, itype, coeffs, esds=None, tmin=8.0, tmax=49.0):
    out = [rec(f"INS {b:2d}I ITYP", (13, f"{itype:5d}"), (18, f"{tmin:10.4f}"),
               (28, f"{tmax:10.4f}"), (38, f"{37556:10d}"))]
    padded = list(coeffs) + [0.0] * (12 - len(coeffs))
    for c in range(3):
        out.append(e15_block(f"INS {b:2d}ICOFF{c + 1}", padded[4 * c:4 * c + 4]))
    if esds is not None:
        pe = list(esds) + [0.0] * (12 - len(esds))
        for c in range(3):
            out.append(e15_block(f"INS {b:2d}IECOF{c + 1}", pe[4 * c:4 * c + 4]))
    return out


def write(tmp_path, text, name="bank.iparm"):
    p = tmp_path / name
    p.write_text(text, encoding="utf-8")
    return p


# ---------------------------------------------------------------- GSAS-I
def test_icons_gives_difc_difa_zero_for_a_pntr_bank(tmp_path):
    """An ICONS record on a PNTR bank yields (DIFC, DIFA,
    ZERO); BNKPAR's TTHETA is the bank angle; everything arrives held."""
    banks = read_gsas_tof_iparm(write(tmp_path, iparm(bank(1), bank(2))))
    assert sorted(banks) == [1, 2]
    src = banks[1].source
    assert (src.difc.value, src.difa.value, src.tzero.value) == (5123.45, -1.23, -12.34)
    assert src.difb.value == 0.0          # GSAS-I has no DIFB field
    assert src.two_theta_bank_deg == 61.2
    assert src.l2_m == 2.5
    assert not any(getattr(src, n).vary for n in ("difc", "difa", "tzero", "difb"))


def test_icons_with_polarisation_columns_is_refused_on_a_neutron_bank(tmp_path):
    """POLA, IPOLA, KRATIO are absent for neutron data, so a non-zero POLA
    is refused, naming its columns."""
    b = bank(1)
    b[0] = icons(1, 5123.45, -1.23, -12.34, tail=f"{0.99:10.4f}")
    with pytest.raises(ValueError, match=r"POLA in columns 53-62 is '0\.9900'"):
        read_gsas_tof_iparm(write(tmp_path, iparm(b)))


# The ICONS tail a writer that fills every field puts on a neutron bank:
# POLA (F10.0, columns 53-62), IPOLA (I5, 63-67) and KRATIO (F10.0, 68-77)
# each written as an explicit zero, right-aligned, the record padded to 80.
ZERO_TAIL = f"{0.0:10.3f}{0:5d}{0.0:10.3f}"


def _icons_tail(tail: str) -> str:
    """Bank 1's ICONS record with ``tail`` from column 53."""
    return icons(1, 5123.45, -1.23, -12.34, tail=tail)


def _read_tail(tmp_path, tail: str, pad: bool = False):
    b = bank(1)
    b[0] = _icons_tail(tail).ljust(80 if pad else 0)
    return read_gsas_tof_iparm(write(tmp_path, iparm(b)))[1].source


def test_explicit_zeros_in_the_absent_icons_fields_read_as_blanks(tmp_path):
    """A blank FORTRAN numeric field reads as zero (ANSI X3.9-1978 §13.5.9
    item (1)), so a writer cannot say "absent" any other way than blank or
    zero, and the two are one record.  Files from a spallation source write
    the zeros; the bank they describe reads exactly as its blank twin."""
    assert ZERO_TAIL == "     0.000    0     0.000"
    assert len(_icons_tail(ZERO_TAIL).ljust(80)) == 80
    blank = _read_tail(tmp_path, "")
    zeros = _read_tail(tmp_path, ZERO_TAIL, pad=True)
    assert (zeros.difc.value, zeros.difa.value, zeros.tzero.value) == (
        blank.difc.value, blank.difa.value, blank.tzero.value) == (
        5123.45, -1.23, -12.34)
    assert zeros.model_dump() == blank.model_dump()


@pytest.mark.parametrize("tail, field, cols, shown", [
    (f"{0.99:10.3f}{0:5d}{0.0:10.3f}", "POLA", "53-62", "0.990"),
    (f"{0.0:10.3f}{1:5d}{0.0:10.3f}", "IPOLA", "63-67", "1"),
    (f"{0.0:10.3f}{0:5d}{0.5:10.3f}", "KRATIO", "68-77", "0.500"),
    # a value float() would underflow to 0.0 is still a non-zero field
    (f"{'1.0E-999':>10}{0:5d}{0.0:10.3f}", "POLA", "53-62", "1.0E-999"),
])
def test_a_non_zero_absent_field_is_still_refused_by_its_columns(
        tmp_path, tail, field, cols, shown):
    """The positive arm: a non-zero POLA, IPOLA or KRATIO is an X-ray
    record's, and each is refused naming its own columns and value."""
    with pytest.raises(ValueError, match=rf"'INS  1 ICONS'.*{field} in columns "
                                         rf"{cols} is '{re.escape(shown)}'.*"
                                         rf"p\. 222"):
        _read_tail(tmp_path, tail)


@pytest.mark.parametrize("tail, field, cols, what", [
    (f"{'zero':>10}", "POLA", "53-62", "a number"),
    (f"{0.0:10.3f}{'n/a':>5}", "IPOLA", "63-67", "an integer"),
    (f"{0.0:10.3f}{'0.0':>5}", "IPOLA", "63-67", "an integer"),  # I5 has no point
    (f"{0.0:10.3f}{0:5d}{'0.0E':>10}", "KRATIO", "68-77", "a number"),
    (f"{0.0:10.3f}{0:5d}{'.':>10}", "KRATIO", "68-77", "a number"),
])
def test_a_non_number_in_an_absent_field_is_refused_by_its_columns(
        tmp_path, tail, field, cols, what):
    with pytest.raises(ValueError, match=rf"{field} in columns {cols} is .*which "
                                         rf"is not {what}"):
        _read_tail(tmp_path, tail)


@pytest.mark.parametrize("pola, ipola, kratio", [
    ("0", "0", "0"),
    ("0.", "-0", "0."),
    ("-0.000", "+0", "-0.000"),
    ("0.0E+00", "00000", "0.0E+00"),
    ("0.0D+00", "0", "+.0"),
    ("0.0+05", "0", "0.0E-3"),      # F input's exponent may be a bare signed integer
])
def test_every_fortran_spelling_of_zero_reads_as_absent(tmp_path, pola, ipola, kratio):
    """``0``, ``0.``, ``-0.000`` and ``0.0E+00`` are all a zero under F and
    I input (§13.5.9.1, §13.5.9.2.1), right-aligned in their own columns."""
    ref = _read_tail(tmp_path, "")
    src = _read_tail(tmp_path, f"{pola:>10}{ipola:>5}{kratio:>10}")
    assert src.model_dump() == ref.model_dump()


def test_a_left_aligned_zero_reads_as_absent(tmp_path):
    """Leading blanks are not significant and, under the default
    ``BLANK='NULL'``, trailing ones are ignored, so a zero written at the
    left of its field is still a zero."""
    ref = _read_tail(tmp_path, "")
    src = _read_tail(tmp_path, f"{'0.000':<10}{'0':<5}{'0.0':<10}")
    assert src.model_dump() == ref.model_dump()


@pytest.mark.parametrize("tail", [
    f"{'0. 0':>10}{0:5d}{0.0:10.3f}",        # POLA: 0.0 or 0.00
    f"{0.0:10.3f}{'0 0':>5}{0.0:10.3f}",     # IPOLA: 00 or 000
    f"{0.0:10.3f}{0:5d}{'0 .0 0':>10}",      # KRATIO: 0.00 or 00.000
])
def test_a_zero_with_embedded_blanks_reads_as_absent(tmp_path, tail):
    """Embedded blanks are ignored under ``BLANK='NULL'`` and are zeros under
    ``BLANK='ZERO'`` (§12.10.1, §13.5.8).  Which mode GSAS opens its file in
    is not stated, but the choice changes a value, never whether it is zero:
    a zero digit inserted into a zero is a zero.  So the field is a zero under
    either reading, and is accepted."""
    ref = _read_tail(tmp_path, "")
    assert _read_tail(tmp_path, tail).model_dump() == ref.model_dump()


@pytest.mark.parametrize("tail, field, cols", [
    (f"{0.0:10.3f}{'1 0':>5}{0.0:10.3f}", "IPOLA", "63-67"),      # 10 or 100
    (f"{0.0:10.3f}{0:5d}{'0.0 5':>10}", "KRATIO", "68-77"),       # 0.05 or 0.005
])
def test_a_non_zero_with_embedded_blanks_is_refused(tmp_path, tail, field, cols):
    """The other half of the embedded-blank rule: a field that is non-zero
    under either blank mode is refused, whichever value it would take."""
    with pytest.raises(ValueError, match=rf"{field} in columns {cols} is"):
        _read_tail(tmp_path, tail)


def test_the_default_type_three_block_is_read_in_the_manuals_order(tmp_path):
    """Set 1 is the default; function 3's 21 coefficients map in the
    p. 148 order, alp → alpha1 (α = α₁/d), sig-* used as written (variances);
    the diagnostic names the order as an assumption and reports CTOF unused."""
    notes = []
    prof = read_gsas_tof_iparm(write(tmp_path, iparm(bank(1))),
                               diagnostics=notes)[1].source.profile_tof
    assert (prof.alpha0.value, prof.alpha1.value) == (0.0, 0.45)
    assert (prof.beta0.value, prof.beta1.value) == (0.055, 0.003)
    assert (prof.sig0.value, prof.sig1.value, prof.sig2.value) == (1.0, 300.0, 2.0)
    assert (prof.gam0.value, prof.gam1.value, prof.gam2.value) == (0.5, 1.5, 0.25)
    assert not any(getattr(prof, f).vary for f in ProfileTOF.model_fields)
    (read,) = [n for n in notes if n.code == "GSAS_IPARM_PROFILE_READ"]
    assert "assumption" in read.message and "CTOF" in read.message
    assert "alp, bet-0, bet-1, sig-0" in read.message


def test_a_type_one_block_maps_its_gaussian_terms(tmp_path):
    """Function 1's 12 coefficients (p. 144), γ left at zero."""
    prof = read_gsas_tof_iparm(write(tmp_path, iparm(bank(1, profile=prcf(1, 1, 1, TYPE1)))))[1] \
        .source.profile_tof
    assert (prof.alpha0.value, prof.alpha1.value) == (0.005, 0.123456)
    assert prof.sig1.value == 234.567 and prof.sig2.value == 11.0
    assert (prof.gam0.value, prof.gam1.value, prof.gam2.value) == (0.0, 0.0, 0.0)


@pytest.mark.parametrize(("ptyp", "ncof"), [(1, 8), (1, 13), (3, 20), (2, 12)])
def test_a_prcf_block_with_the_wrong_ncof_is_refused_by_name(tmp_path, ptyp, ncof):
    """NCOF must be 12 / 15 / 21 for PTYP 1 / 2 / 3; a short
    block is not padded and a long one is not truncated.  The refusal cites
    the manual's page, and a short block's names the fix; an 8-slot type-1
    block names the legacy reader instead."""
    coeffs = [0.1] * ncof
    text = iparm(bank(1, profile=prcf(1, 1, ptyp, coeffs)))
    with pytest.raises(ValueError, match=f"function {ptyp} with {ncof} coefficients") as e:
        read_gsas_tof_iparm(write(tmp_path, text))
    page = {1: 144, 2: 147, 3: 148}[ptyp]
    assert f"(p. {page})" in str(e.value)
    if (ptyp, ncof) == (1, 8):
        assert "read_lansce_iparm" in str(e.value)
        assert "To read it" not in str(e.value)
    elif ncof < {1: 12, 2: 15, 3: 21}[ptyp] and ptyp != 2:
        assert f"To read it, find which {ncof} terms" in str(e.value)
    else:   # a long block left nothing out; a padded function 2 is refused
        assert "To read it" not in str(e.value)


def test_a_non_zero_anisotropic_term_is_refused_not_dropped(tmp_path):
    """S1ec etc. belong with the microstructure machinery."""
    coeffs = list(TYPE1)
    coeffs[7] = 0.25                       # s1ec
    with pytest.raises(ValueError, match="s1ec = 0.25"):
        read_gsas_tof_iparm(write(tmp_path, iparm(bank(1, profile=prcf(1, 1, 1, coeffs)))))


@pytest.mark.parametrize("numbered", [True, False], ids=["PRCF1", "PRCF"])
@pytest.mark.parametrize("ptyp", [2, 4, 5])
def test_a_default_set_of_a_function_not_evaluated_is_declined_in_both_spellings(
        tmp_path, ptyp, numbered):
    """PTYP 4 and 5 and the Ikeda-Carpenter PTYP 2 are declined when they are
    the default, whether the file writes the set's number or not (Yue,
    2026-12-04, WP-2146: one input, one reading, one outcome).  The bank keeps
    its calibration, the profile is all zero, and the warning names the
    function and the key as the file spelled it."""
    records = prcf(1, 1, ptyp, [0.1] * (15 if ptyp == 2 else 12))
    if not numbered:
        records = [line.replace("PRCF1", "PRCF ", 1) for line in records]
    notes = []
    got = read_gsas_tof_iparm(write(tmp_path, iparm(bank(1, profile=records))),
                              diagnostics=notes)
    src = got[1].source
    assert (src.difc.value, src.difa.value, src.tzero.value) == (5123.45, -1.23, -12.34)
    assert src.profile_tof == fixed_default_profile()
    (declined,) = [n for n in notes if n.code == "GSAS_IPARM_PROFILE_DECLINED"]
    assert declined.level == "warning"
    assert declined.where == ["bank 1", "PRCF1" if numbered else "PRCF"]
    assert f"profile function {ptyp}" in declined.message
    assert "calibration is read" in declined.message
    # only the Ikeda-Carpenter shape moves the peak origin under the calibration
    assert ("peak origin" in declined.message) == (ptyp == 2)
    assert not [n for n in notes if n.code == "GSAS_IPARM_PROFILE_READ"]
    # the unnumbered spelling is still recorded as read as set 1
    assumed = [n for n in notes if n.code == "GSAS_IPARM_SET_NUMBER_ASSUMED"]
    assert len(assumed) == (0 if numbered else 1)


#: POLARIS bank 5's shape (issue #1447): sig-0 = 0 and a negative sig-2, so
#: σ²(d) = 29.2187 d² − 1.81041 d⁴ is positive for d < 4.02 Å.
NEGATIVE_SIG2 = [0.45, 0.055, 0.003, 0.0, 29.2187, -1.81041] + [0.0] * 15


def polaris_bank(tmax_ms: float = 20.4, spectrum: bool = True):
    lines = [icons(1, 7391.35, -2.16, 1.88), bnkpar(1, 1.0, 146.8)]
    if spectrum:
        lines += spectrum_records(1, 0, [], tmin=0.8, tmax=tmax_ms)
    return lines + prcf(1, 1, 3, NEGATIVE_SIG2)


def test_a_negative_sig2_reads_where_the_variance_is_positive_over_the_banks_range(
        tmp_path):
    """The bank's I ITYP window, 0.8-20.4 ms, is d 0.108-2.762 Å through its
    calibration, and σ² > 0 there.  The value is read as written, without the
    schema's floor at zero, and the report says where σ² turns negative."""
    notes = []
    got = read_gsas_tof_iparm(write(tmp_path, iparm(polaris_bank())), diagnostics=notes)
    sig2 = got[1].source.profile_tof.sig2
    assert sig2.value == -1.81041 and not sig2.vary
    assert sig2.unit == ProfileTOF().sig2.unit
    (read,) = [n for n in notes if n.code == "GSAS_IPARM_PROFILE_READ"]
    assert "range 0.108-2.762 Å and turns negative past d = 4.017 Å" in read.message


def test_a_negative_sig2_is_refused_where_the_variance_turns_negative_in_range(
        tmp_path):
    """A window to 40 ms reaches d ≈ 5.4 Å, past where σ² crosses zero."""
    with pytest.raises(ValueError, match=r"sig2 = -1\.81041 makes the variance .* "
                                         r"inside the bank's own range"):
        read_gsas_tof_iparm(write(tmp_path, iparm(polaris_bank(tmax_ms=40.0))))


def test_a_negative_sig2_is_refused_where_the_bank_states_no_range(tmp_path):
    """No I ITYP record, no window: the per-coefficient sign test stands."""
    with pytest.raises(ValueError, match="states no flight-time range"):
        read_gsas_tof_iparm(write(tmp_path, iparm(polaris_bank(spectrum=False))))


def test_a_negative_sig2_is_refused_where_the_window_maps_to_no_d_range(tmp_path):
    """A window starting below ZERO gives no d range; the refusal says the
    window does not map, rather than that the bank has none."""
    lines = [icons(1, 7391.35, -2.16, 900.0), bnkpar(1, 1.0, 146.8)]
    lines += spectrum_records(1, 0, [], tmin=0.8, tmax=20.4)
    with pytest.raises(ValueError, match="lie above ZERO"):
        read_gsas_tof_iparm(write(tmp_path, iparm(lines + prcf(1, 1, 3, NEGATIVE_SIG2))))


def test_a_negative_sig0_or_sig1_is_still_refused_by_its_sign(tmp_path):
    """Only sig-2's test moved (the handover says why)."""
    for k in (3, 4):
        coeffs = list(TYPE3)
        coeffs[k] = -1.0
        with pytest.raises(ValueError, match="is a variance coefficient and is negative"):
            read_gsas_tof_iparm(write(tmp_path, iparm(bank(1, profile=prcf(1, 1, 3, coeffs)))))


def test_a_non_default_set_is_reported_and_skipped(tmp_path):
    """The first set is the default regardless of PTYP; the rest are
    not read (here a type-4 alternative, which is also not evaluated)."""
    notes = []
    profile = prcf(1, 1, 3, TYPE3) + prcf(1, 2, 4, [0.3] * 12)
    got = read_gsas_tof_iparm(write(tmp_path, iparm(bank(1, profile=profile))),
                              diagnostics=notes)[1].source.profile_tof
    assert got.alpha1.value == 0.45
    declined = [n for n in notes if n.code == "GSAS_IPARM_PROFILE_DECLINED"]
    assert len(declined) == 1 and "set 2" in declined[0].message


def test_prcf_set_numbers_must_be_the_documented_ones(tmp_path):
    """N = 1 … NTYP; a zero set number is not a documented key, and
    without set 1 the default is unstated."""
    zero = [line.replace("PRCF1", "PRCF0") for line in prcf(1, 1, 3, TYPE3)]
    with pytest.raises(ValueError, match="set number"):
        read_gsas_tof_iparm(write(tmp_path, iparm(bank(1, profile=zero))))
    with pytest.raises(ValueError, match="without set 1"):
        read_gsas_tof_iparm(write(tmp_path, iparm(bank(1, profile=prcf(1, 2, 3, TYPE3)))))


#: The shape of an older ISIS GEM calibration file (a COMM line, ``BNKPAR`` with
#: its trailing fields, ``I ITYP 0``, and a PRCF set written with no set
#: number: ``PRCF  `` then ``PRCF 1`` … ``PRCF 4``), with invented numbers.
UNNUMBERED_PRCF = (
    "COMM  synthetic, laid out as an older ISIS writer's file\n"
    "INS   BANK  1\n"
    "INS   HTYPE   PNTR\n"
    "INS  1 ICONS    500.00     -0.10     -1.00\n"
    "INS  1BNKPAR    2.0000      9.00      0.00    .00000     .3000    1    1\n"
    "INS  1I ITYP    0    1.000     25.000       2\n"
    "INS  1PRCF      2   15   0.00100\n"
    "INS  1PRCF 1   0.000000E+00   0.200000E+00   0.300000E+02   0.500000E+02\n"
    "INS  1PRCF 2   0.000000E+00   0.150000E+03   0.000000E+00   0.000000E+00\n"
    "INS  1PRCF 3   0.000000E+00   0.000000E+00   0.000000E+00   0.000000E+00\n"
    "INS  1PRCF 4   0.000000E+00   0.000000E+00   0.000000E+00\n"
)


#: The shape of an ISIS HRPD or POLARIS file's profile set: a type-3 set
#: written with no set number (``PRCF  `` then ``PRCF 1`` … ``PRCF 6``), with
#: invented numbers at the files' column widths.
LONE_TYPE3 = (
    ["INS  1PRCF      3   21   0.00100"]
    + [line.replace("PRCF1", "PRCF ") for line in prcf(1, 1, 3, TYPE3)[1:]])


def test_a_lone_set_without_its_number_is_read_as_set_one(tmp_path):
    """One set in the bank has one reading: set 1, the default.  The read is
    recorded, and the coefficients are the numbered set's."""
    notes = []
    got = read_gsas_tof_iparm(write(tmp_path, iparm(bank(1, profile=LONE_TYPE3))),
                              diagnostics=notes)
    numbered = read_gsas_tof_iparm(write(tmp_path, iparm(bank(1)), "n.iparm"))
    assert got[1].source.profile_tof == numbered[1].source.profile_tof
    (assumed,) = [n for n in notes if n.code == "GSAS_IPARM_SET_NUMBER_ASSUMED"]
    assert assumed.level == "info"
    assert assumed.where == ["bank 1", "PRCF"]
    assert "read as set 1" in assumed.message
    (read,) = [n for n in notes if n.code == "GSAS_IPARM_PROFILE_READ"]
    assert read.where == ["bank 1", "PRCF"]     # the key as the file spelled it
    assert not [n for n in notes if n.code == "GSAS_IPARM_PROFILE_DECLINED"]
    # read as set 1, the lone set meets every later check
    short = [LONE_TYPE3[0].replace("   21", "   14")] + LONE_TYPE3[1:5]
    with pytest.raises(ValueError, match="with 14 coefficients"):
        read_gsas_tof_iparm(write(tmp_path, iparm(bank(1, profile=short)), "s.iparm"))


def test_a_lone_set_of_a_function_not_evaluated_is_declined_and_the_bank_read(
        tmp_path):
    """The older GEM shape: its one unnumbered set declares function 2, which
    this package does not evaluate.  The bank's calibration is read and the
    profile is left at zero, as PR #1503 had it, the decline naming the
    function.  The set is read as set 1 first, so a numbered set 1 of
    function 2 meets the same decline (Yue, 2026-12-04, WP-2146)."""
    notes = []
    got = read_gsas_tof_iparm(write(tmp_path, UNNUMBERED_PRCF), diagnostics=notes)
    src = got[1].source
    assert (src.difc.value, src.difa.value, src.tzero.value) == (500.0, -0.1, -1.0)
    assert src.two_theta_bank_deg == 9.0
    assert src.profile_tof == fixed_default_profile()
    (declined,) = [n for n in notes if n.code == "GSAS_IPARM_PROFILE_DECLINED"]
    assert declined.level == "warning"
    assert "profile function 2" in declined.message
    assert [n.code for n in notes if n.code == "GSAS_IPARM_SET_NUMBER_ASSUMED"] == [
        "GSAS_IPARM_SET_NUMBER_ASSUMED"]


def test_a_lone_legacy_type1_block_is_declined_not_sent_to_the_legacy_reader(tmp_path):
    """An unnumbered 8-coefficient type-1 set is the legacy LANSCE block, which
    the legacy reader restates only under a numbered key.  Refusing it with
    the pointer would send the caller to a reader refusing the same file, so
    both readers decline it and read the bank."""
    from rietx.io.legacy import read_lansce_iparm
    lone8 = [line.replace("PRCF1", "PRCF ")
             for line in prcf(1, 1, 1, TYPE1[:8], ncof=8)]
    p = write(tmp_path, iparm(bank(1, profile=lone8)))
    for reader in (read_gsas_tof_iparm, read_lansce_iparm):
        notes = []
        assert reader(p, diagnostics=notes)[1].source.profile_tof == fixed_default_profile()
        (declined,) = [n for n in notes if n.code == "GSAS_IPARM_PROFILE_DECLINED"]
        assert "legacy LANSCE layout" in declined.message


def test_an_unnumbered_set_beside_a_numbered_one_is_declined(tmp_path):
    """Beside a numbered set the unnumbered one has two readings, so it is
    only reported, and the numbered set 1 is read."""
    notes = []
    both = UNNUMBERED_PRCF + "\n".join(prcf(1, 1, 3, TYPE3)) + "\n"
    got = read_gsas_tof_iparm(write(tmp_path, both, "both.iparm"), diagnostics=notes)
    assert got[1].source.profile_tof.alpha1.value == 0.45
    declined = [n for n in notes if n.code == "GSAS_IPARM_PROFILE_DECLINED"]
    assert [n.level for n in declined] == ["info"]
    assert "set number in column 11" in declined[0].message
    assert not [n for n in notes if n.code == "GSAS_IPARM_SET_NUMBER_ASSUMED"]
    # two unnumbered sets in one bank: declined, and the bank has no profile
    two = iparm(bank(1, profile=LONE_TYPE3 + LONE_TYPE3[:1]))
    notes = []
    got = read_gsas_tof_iparm(write(tmp_path, two, "two.iparm"), diagnostics=notes)
    assert got[1].source.profile_tof == fixed_default_profile()
    assert [n.level for n in notes if n.code == "GSAS_IPARM_PROFILE_DECLINED"] == [
        "warning"]


def test_the_whole_older_isis_shape_reads_through_the_legacy_reader(tmp_path):
    """The real file also writes a wide TTHETA one column across the
    TTHETA/TILT boundary on its high-angle banks.  The strict reader refuses
    that record (§ Column overrun); the legacy reader re-reads it by tokens,
    and with the unnumbered set declined the whole file comes back."""
    from rietx.io.legacy import read_lansce_iparm
    text = UNNUMBERED_PRCF.replace(
        "INS  1BNKPAR    2.0000      9.00      0.00",
        "INS  1BNKPAR    2.0000      99.00     0.00")
    with pytest.raises(ValueError, match="runs across the boundary"):
        read_gsas_tof_iparm(write(tmp_path, text))
    notes = []
    got = read_lansce_iparm(write(tmp_path, text), diagnostics=notes)
    assert got[1].source.two_theta_bank_deg == 99.0
    assert got[1].source.profile_tof == fixed_default_profile()
    assert {n.code for n in notes} >= {"GSAS_IPARM_LEGACY_LAYOUT",
                                       "GSAS_IPARM_PROFILE_DECLINED"}


def test_the_profile_is_the_same_whether_or_not_diagnostics_were_asked_for(tmp_path):
    """What a reader returns never depends on the diagnostics channel."""
    p = write(tmp_path, iparm(bank(1)))
    assert (read_gsas_tof_iparm(p)[1].model_dump()
            == read_gsas_tof_iparm(p, diagnostics=[])[1].model_dump())


@pytest.mark.parametrize("htype", ["PXCR", "PNCR", "WHAT"])
def test_an_htype_not_beginning_pnt_is_refused(tmp_path, htype):
    """Only a neutron TOF powder bank (PNT…) is read."""
    with pytest.raises(ValueError, match="HTYPE"):
        read_gsas_tof_iparm(write(tmp_path, iparm(bank(1), htype=htype)))


def test_a_bank_with_no_angle_is_refused(tmp_path):
    """GSAS Technical Manual p. 222: BNKPAR is 'not needed for CW
    instruments' — it is a TOF bank's record, and without TTHETA there is no
    bank angle."""
    b = [line for line in bank(1) if "BNKPAR" not in line]
    with pytest.raises(ValueError, match="no BNKPAR record"):
        read_gsas_tof_iparm(write(tmp_path, iparm(b)))


def _with(b, key, line):
    """``b`` with the record whose key contains ``key`` replaced by ``line``."""
    return [line if key in old[:12] else old for old in b]


def test_a_number_running_across_a_field_boundary_is_refused(tmp_path):
    """Module docstring § Column overrun: a file written by hand put TTHETA
    ``61.20`` in columns 30-34, so TTHETA's own columns 23-32 held ``61.``
    and read 61.0 with no word said.  It is refused, naming the record, both
    fields' columns and the raw text."""
    b = _with(bank(1), "BNKPAR", rec("INS  1BNKPAR", (13, f10(2.5)), (30, "61.20")))
    with pytest.raises(ValueError, match=r"'INS  1BNKPAR'.*'61\.20' in columns "
                                         r"30-34.*TTHETA \(columns 23-32\).*TILT "
                                         r"\(columns 33-42\)"):
        read_gsas_tof_iparm(write(tmp_path, iparm(b)))


def test_trailing_zeros_past_the_last_field_are_read_and_recorded(tmp_path):
    """The HRPD file writes CTOF ``0.001000`` in columns 26-33, one column past
    CTOF's 23-32 into columns no field claims.  The column read ``0.00100``
    and the token read are one number, so it is read and recorded once."""
    header = rec("INS  1PRCF1 ", (13, "    3"), (18, "   21"), (26, "0.001000"))
    profile = [header] + prcf(1, 1, 3, TYPE3)[1:]
    notes = []
    got = read_gsas_tof_iparm(write(tmp_path, iparm(bank(1, profile=profile))),
                              diagnostics=notes)
    assert got[1].source.profile_tof.alpha1.value == 0.45
    (read,) = [n for n in notes if n.code == "GSAS_IPARM_TRAILING_ZEROS_READ"]
    assert read.level == "info"
    assert read.where == ["INS  1PRCF1"]
    assert "'0.001000' in columns 26-33, running past CTOF's columns 23-32" in read.message
    assert "read as 0.001" in read.message


def test_trailing_zeros_after_a_lowercase_d_exponent_are_read(tmp_path):
    """The column read accepts ``d`` as the exponent letter, so the overrun
    test does too."""
    header = rec("INS  1PRCF1 ", (13, "    3"), (18, "   21"), (26, "1.000d00"))
    profile = [header] + prcf(1, 1, 3, TYPE3)[1:]
    notes = []
    read_gsas_tof_iparm(write(tmp_path, iparm(bank(1, profile=profile))),
                        diagnostics=notes)
    assert [n.code for n in notes].count("GSAS_IPARM_TRAILING_ZEROS_READ") == 1


@pytest.mark.parametrize("text, col, why", [
    ("0.001005", 26, "a digit that is not zero"),
    ("10000000", 26, "zeros that change an integer's value"),
])
def test_any_other_overrun_past_the_last_field_is_still_refused(tmp_path, text, col,
                                                                why):
    """Only zeros that leave the number unchanged are read; every other
    overrun keeps the column-boundary refusal."""
    header = rec("INS  1PRCF1 ", (13, "    3"), (18, "   21"), (col, text))
    profile = [header] + prcf(1, 1, 3, TYPE3)[1:]
    with pytest.raises(ValueError, match="runs across the boundary"):
        read_gsas_tof_iparm(write(tmp_path, iparm(bank(1, profile=profile))))


def test_trailing_zeros_across_an_inner_boundary_are_still_refused(tmp_path):
    """A zero spilling into the *next* field's columns is that field's digit
    too, so it has two readings and stays refused."""
    b = _with(bank(1), "BNKPAR", rec("INS  1BNKPAR", (13, f10(2.5)), (27, "61.2000")))
    with pytest.raises(ValueError, match="runs across the boundary"):
        read_gsas_tof_iparm(write(tmp_path, iparm(b)))


def test_the_right_aligned_record_reads_its_angle(tmp_path):
    """The same record right-aligned."""
    b = _with(bank(1), "BNKPAR", "INS  1BNKPAR      2.50     61.20")
    src = read_gsas_tof_iparm(write(tmp_path, iparm(b)))[1].source
    assert (src.two_theta_bank_deg, src.l2_m) == (61.20, 2.5)


def test_packed_full_width_fields_are_two_numbers(tmp_path):
    """A right-aligned field whose first column is occupied is full, so two
    fields touching with no blank anywhere in the right one are read as two —
    the class the check cannot tell from an overrun ending on a boundary."""
    b = _with(bank(1), "BNKPAR", rec("INS  1BNKPAR", (13, f10(2.5)),
                                     (23, "61.2000000")))
    coeffs = [0.45, 0.055, 0.003, 1.0]
    full = rec("INS  1PRCF11", *((13 + 15 * k, f"{v:15.9E}")
                                 for k, v in enumerate(coeffs)))
    assert all(len(f"{v:15.9E}") == 15 for v in coeffs)
    b = _with(b, "PRCF11", full)
    src = read_gsas_tof_iparm(write(tmp_path, iparm(b)))[1].source
    assert src.two_theta_bank_deg == 61.2
    assert (src.profile_tof.alpha1.value, src.profile_tof.sig0.value) == (0.45, 1.0)


def test_a_blank_field_still_reads_as_zero(tmp_path):
    """The check is about occupied columns; a blank DIST keeps the FORTRAN
    reading of zero, which the reader carries as no flight path."""
    b = _with(bank(1), "BNKPAR", rec("INS  1BNKPAR", (23, f10(61.2))))
    src = read_gsas_tof_iparm(write(tmp_path, iparm(b)))[1].source
    assert (src.two_theta_bank_deg, src.l2_m) == (61.2, None)


@pytest.mark.parametrize("key, line, fields", [
    ("BANK", rec("INS   BANK  ", (17, "12")), "NBANK"),
    (" ICONS", rec("INS  1 ICONS", (13, "   5123.45"), (23, "3"), (33, f10(-12.34))),
     "DIFC"),
    (" ICONS", rec("INS  1 ICONS", (13, f10(5123.45)), (23, f10(-1.23)),
                   (38, "-12.34")), "ZERO .columns 33-42. and the 10X skip"),
    ("BNKPAR", rec("INS  1BNKPAR", (13, f10(2.5)), (23, f10(61.2)), (63, "    1"),
                   (68, "    12"), (74, "3")), "ITUBE"),
    ("PRCF1 ", rec("INS  1PRCF1 ", (13, "    3"), (18, "   21"), (23, "0.01")),
     "NCOF .columns 18-22. and CTOF"),
    ("PRCF11", rec("INS  1PRCF11", (13, e15(0.45)), (28, e15(0.055)),
                   (43, "3.000000E-03"), (58, e15(1.0))), "coefficient field 2"),
])
def test_every_parsed_record_is_checked(tmp_path, key, line, fields):
    """Every fixed-column record the reader parses carries the check, the
    columns after the last field included."""
    text = iparm(bank(1)).splitlines()
    text = [line if key in old[:12] else old for old in text]
    with pytest.raises(ValueError, match=f"runs across the boundary.*{fields}"):
        read_gsas_tof_iparm(write(tmp_path, "\n".join(text) + "\n"))


def test_the_spectrum_records_are_checked(tmp_path):
    """I ITYP and the ICOFF block (spectrum records) carry the check too."""
    spec = spectrum_records(1, 1, ELEVEN)
    spec[0] = rec("INS  1I ITYP", (13, "    1"), (18, "   8.00001"), (28, "5"))
    with pytest.raises(ValueError, match="runs across.*TMIN"):
        read_gsas_tof_iparm(write(tmp_path, iparm(bank(1, spectrum=spec))))
    spec = spectrum_records(1, 1, ELEVEN)
    spec[1] = spec[1][:72] + "12"
    with pytest.raises(ValueError, match="runs across.*coefficient field 4.*after "
                                         "the last field"):
        read_gsas_tof_iparm(write(tmp_path, iparm(bank(1, spectrum=spec))))


def test_nbank_and_the_banks_present_must_agree(tmp_path):
    """The per-bank records repeat for each of NBANK banks."""
    with pytest.raises(ValueError, match="bank 2 has no ICONS"):
        read_gsas_tof_iparm(write(tmp_path, iparm(bank(1), nbank=2)))
    with pytest.raises(ValueError, match="NBANK is 1"):
        read_gsas_tof_iparm(write(tmp_path, iparm(bank(1), bank(2), nbank=1)))


# ---------------------------------------------------------- incident spectrum
ELEVEN = [5.0, 0.8, 0.11, 0.9, 0.0045, 1.0, 5e-4, -1.4, 3.4e-4, 0.0, 0.0]


def test_ityp_and_icoff_are_read_in_milliseconds_with_their_esds(tmp_path):
    """ITYP's TMIN/TMAX are ms (carried in µs), ICOFF are
    the coefficients (in ms units), IECOF their esds; IECOR and CHKSUM have no
    slot and are reported dropped."""
    notes = []
    spec_recs = spectrum_records(1, 1, ELEVEN, esds=[0.1] * 11)
    spec_recs.append(rec("INS  1IECOR1", (13, " 1.000-0.093")))
    src = read_gsas_tof_iparm(write(tmp_path, iparm(bank(1, spectrum=spec_recs))),
                              diagnostics=notes)[1].source
    sp = src.incident_spectrum
    assert sp.itype == 1
    assert (sp.tof_min_us, sp.tof_max_us) == (8000.0, 49000.0)
    assert [p.value for p in sp.coefficients] == pytest.approx(ELEVEN)
    assert len(sp.coefficients) == 11
    assert sp.coefficients[0].stderr == pytest.approx(0.1)
    assert not any(p.vary for p in sp.coefficients)
    (dropped,) = [n for n in notes if n.code == "GSAS_IPARM_FIELD_DROPPED"]
    assert "IECOR1" in dropped.where and "CHKSUM" in dropped.where


def test_no_ityp_record_is_no_spectrum(tmp_path):
    """A bank declaring no ITYP carries none (ITYP 0)."""
    sp = read_gsas_tof_iparm(write(tmp_path, iparm(bank(1))))[1].source.incident_spectrum
    assert sp.itype == 0 and sp.coefficients == []


def test_a_spectrum_block_that_disagrees_with_its_type_is_refused(tmp_path):
    """A short block, a non-zero unused slot, the inferred
    fifth pair non-zero, ITYP 10 and an undefined ITYP — each refused by name."""
    good = spectrum_records(1, 1, ELEVEN)
    short = [r for r in good if "ICOFF3" not in r]
    with pytest.raises(ValueError, match="holds"):
        read_gsas_tof_iparm(write(tmp_path, iparm(bank(1, spectrum=short))))
    gap = [r for r in good if "ICOFF2" not in r]
    with pytest.raises(ValueError, match="consecutive run"):
        read_gsas_tof_iparm(write(tmp_path, iparm(bank(1, spectrum=gap))))
    with pytest.raises(ValueError, match="P12 = 0.7"):
        read_gsas_tof_iparm(write(tmp_path, iparm(bank(1, spectrum=spectrum_records(
            1, 1, ELEVEN + [0.7])))))
    with pytest.raises(ValueError, match="P10 = 70000.0 is non-zero") as err:
        read_gsas_tof_iparm(write(tmp_path, iparm(bank(1, spectrum=spectrum_records(
            1, 1, ELEVEN[:9] + [70000.0, 0.1])))))
    assert "prints no exponent for the fifth" in str(err.value)
    assert str(err.value).endswith("read by rietx.io.legacy.read_lansce_iparm")
    with pytest.raises(ValueError, match="point-by-point"):
        read_gsas_tof_iparm(write(tmp_path, iparm(bank(1, spectrum=spectrum_records(
            1, 10, [])))))
    with pytest.raises(ValueError, match="ITYP 7 is not an incident-spectrum"):
        read_gsas_tof_iparm(write(tmp_path, iparm(bank(1, spectrum=spectrum_records(
            1, 7, ELEVEN)))))


# ------------------------------------------------------------------ GSAS-II
INSTPRM = """\
#GSAS-II instrument parameter file
Type:PNT
Bank:1.0
fltPath:41.527
2-theta:90.0
Azimuth:0.0
difC:19873.4106827
difA:-0.734106295581
difB:0.0
Zero:0.0
alpha:4.0
beta-0:0.001
beta-1:3.63
beta-q:0.0
sig-0:0.0
sig-1:10.0
sig-2:391.208417563
sig-q:0.0
X:0.0
Y:0.0
Z:0.0
"""


def test_an_instprm_reads_the_named_keys(tmp_path):
    """DifC/difA/difB/Zero, alpha → alpha1, beta-0/1, sig-0/1/2, Z/X/Y →
    gam0/1/2; the named-but-lawless keys at 0 and the metadata are reported
    dropped."""
    notes = []
    ins = read_gsas2_instprm(write(tmp_path, INSTPRM, "b.instprm"), diagnostics=notes)
    src = ins.source
    assert src.difc.value == pytest.approx(19873.4106827)
    assert src.difa.value == pytest.approx(-0.734106295581)
    assert src.two_theta_bank_deg == 90.0
    prof = src.profile_tof
    assert (prof.alpha0.value, prof.alpha1.value) == (0.0, 4.0)
    assert (prof.beta0.value, prof.beta1.value) == (0.001, 3.63)
    assert prof.sig2.value == pytest.approx(391.208417563)
    (dropped,) = [n for n in notes if n.code == "GSAS2_INSTPRM_FIELD_DROPPED"]
    assert {"beta-q", "sig-q", "Bank", "fltPath"} <= set(dropped.where)
    assert not {"Z", "X", "Y"} & set(dropped.where)


def test_an_unknown_instprm_key_is_refused_with_the_key_in_the_message(tmp_path):
    """Never read an unrecognised key as zero."""
    with pytest.raises(ValueError, match="'alpha-7'"):
        read_gsas2_instprm(write(tmp_path, INSTPRM + "alpha-7:0.0\n", "b.instprm"))


@pytest.mark.parametrize("key", ["beta-q", "sig-q"])
def test_a_non_zero_coefficient_with_no_published_law_is_refused(tmp_path, key):
    """Beta-q and sig-q have no published TOF law, and their measured laws
    have no slot in the bank profile (WP-2331), so a non-zero value is
    refused by name."""
    text = INSTPRM.replace(f"\n{key}:0.0\n", f"\n{key}:0.31\n")
    with pytest.raises(ValueError, match=f"{key} is 0.31"):
        read_gsas2_instprm(write(tmp_path, text, "b.instprm"))


def test_difb_is_carried(tmp_path):
    """A non-zero difB is read, never silently dropped."""
    src = read_gsas2_instprm(write(tmp_path, INSTPRM.replace("difB:0.0", "difB:-24.5"),
                                   "b.instprm")).source
    assert src.difb.value == -24.5


def test_the_unpublished_grammar_is_refused_outside_its_observed_subset(tmp_path):
    """A line without ':' or a repeated key (how a second bank would
    appear) is refused with a message that says the grammar is not published."""
    with pytest.raises(ValueError, match="not published"):
        read_gsas2_instprm(write(tmp_path, INSTPRM + "garbage line\n", "b.instprm"))
    with pytest.raises(ValueError, match="appears twice"):
        read_gsas2_instprm(write(tmp_path, INSTPRM + "difC:1.0\n", "b.instprm"))


def test_bank_selection_is_the_constant_wavelength_arms(tmp_path):
    """A time-of-flight ``.instprm`` is read as its one bank, so ``bank=`` is
    refused rather than ignored."""
    with pytest.raises(ValueError, match="bank=2"):
        read_gsas2_instprm(write(tmp_path, INSTPRM, "b.instprm"), bank=2)


def test_a_negative_variance_is_refused(tmp_path):
    """sig-* are variance coefficients."""
    with pytest.raises(ValueError, match="negative"):
        read_gsas2_instprm(write(tmp_path, INSTPRM.replace("sig-1:10.0", "sig-1:-10.0"),
                                 "b.instprm"))


def test_both_tof_readers_state_the_preset_s_geometry(tmp_path):
    """A read bank is in the geometry ``Instrument.tof_neutron_bank`` states,
    never the hand-built ``unstated`` (WP-2015): neither file format has a
    geometry field for a fit to ask about."""
    banks = read_gsas_tof_iparm(write(tmp_path, iparm(bank(1))))
    ins = read_gsas2_instprm(write(tmp_path, INSTPRM, "b.instprm"))
    assert banks[1].geometry.kind == ins.geometry.kind == "debye_scherrer"
