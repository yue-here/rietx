"""The automatic divergence slit (WP-2424): what each format states of it."""

from __future__ import annotations

import pytest

import rietx as rx
from tests.test_readers import _write_pdcif, write_brml, write_udf, write_uxd, write_xrdml

CODE = "PATTERN_AUTOMATIC_DIVERGENCE_SLIT"
AUTO = ('<divergenceSlit id="1" name="Programmable divergence slit" '
        'xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" '
        'xsi:type="automaticDivergenceSlitType">'
        '<irradiatedLength unit="mm">10.0</irradiatedLength>'
        '<offset unit="mm">0.00</offset></divergenceSlit>')
FIXED = ('<divergenceSlit id="2" name="Fixed slit 1/2°" '
         'xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" '
         'xsi:type="fixedDivergenceSlitType"><height unit="mm">0.76</height>'
         '</divergenceSlit>')


def _read(p, **options):
    found: list = []
    pat = rx.read_pattern(p, diagnostics=found, **options)
    slit = {k: v for k, v in pat.metadata.items()
            if k in {"divergence_slit", "irradiated_length_mm"}}
    return pat, slit, [d for d in found if d.code == CODE]


# ---------------------------------------------------------------- the readers
@pytest.mark.parametrize("incident,kind", [
    (AUTO, "automatic"), (AUTO + FIXED, "automatic"), (FIXED + AUTO, "automatic"),
    (FIXED, "fixed"), ("", None)])
def test_an_xrdml_slit_is_read_by_its_type(incident, kind, tmp_path):
    pat, slit, found = _read(write_xrdml(tmp_path / "s.xrdml", incident=incident))
    assert slit.get("divergence_slit") == kind
    assert pat.intensity == [10, 20, 30, 40]
    assert len(found) == (kind == "automatic")
    if found:
        assert slit["irradiated_length_mm"] == "10.0"
        assert "illuminate 10 mm" in found[0].message
        assert found[0].level == "warning"


def test_unapplied_xrdml_divergence_corrections_are_named(tmp_path):
    p = write_xrdml(tmp_path / "s.xrdml", incident=AUTO)
    text = p.read_text(encoding="utf-8")
    p.write_text(text.replace("<commonCountingTime", "<divergenceCorrections>2 2 1 1"
                              "</divergenceCorrections><commonCountingTime"),
                 encoding="utf-8")
    pat, _, found = _read(p)
    assert pat.intensity == [10, 20, 30, 40]
    assert "<divergenceCorrections> were not applied" in found[0].message


@pytest.mark.parametrize("mode,side,said", [
    ("FixedSampleIllumination", "PrimaryTrack", True),
    ("FixedSampleIllumination", "SecondaryTrack", False),
    ("Slitwidth", "PrimaryTrack", False)])
def test_a_brml_slit_needs_its_mode_and_its_side(mode, side, said, tmp_path):
    """A D8 has a second motorised slit behind the specimen, and either can
    hold one width."""
    optics = (f'<InfoData xsi:type="VarSlitInfoData" LogicName="MotorizedSlit" '
              f'Mode="{mode}"><BeringInfo ObjectPath="/Device/Goniometer/{side}/S" />'
              f'<{mode} Unit="mm" Value="12" /></InfoData>')
    rows = [(1.0, 1, 10 + 0.02 * i, 5 + 0.01 * i, 40 + i % 3) for i in range(9)]
    _, slit, found = _read(write_brml(tmp_path / "s.brml",
                                      [dict(rows=rows, optics=optics)]))
    assert bool(found) is said
    assert slit == ({"divergence_slit": "automatic", "irradiated_length_mm": "12.0"}
                    if said else {})


def test_a_uxd_range_states_its_own_slit(tmp_path):
    """The header persists over ranges, so a second range's fixed slit has to
    replace the first range's automatic one."""
    p = tmp_path / "two.uxd"
    block = "_DRIVE='COUPLED'\n{}\n_STEPTIME=1.0\n_STEPSIZE=0.02\n_START=10.0\n_COUNTS\n 47 37 49 43\n"
    p.write_text("_FILEVERSION=2\n" + "".join(block.format(k) for k in (
        "_VARDIVERGENCE='V6'", "_DIVERGENCE=0.5", "_VARDIVERGENCE = Unkn")),
        encoding="utf-8")
    slits = [_read(p, scan=k) for k in range(3)]
    assert [s for _, s, _ in slits] == [
        {"divergence_slit": "automatic", "irradiated_length_mm": "6.0"},
        {"divergence_slit": "fixed"}, {}]
    assert [len(f) for _, _, f in slits] == [1, 0, 0]


@pytest.mark.parametrize("flag,said", [("yes", True), ("no", False), ("?", False)])
def test_a_pdcif_states_constant_illumination(flag, said, tmp_path):
    p = _write_pdcif(tmp_path / "s.cif", {
        "_pd_meas_2theta_scan": [10.0, 10.1, 10.2],
        "_pd_meas_counts_total": [40, 41, 39]})
    head, rest = p.read_text(encoding="utf-8").split("\n", 1)
    p.write_text(f"{head}\n_pd_instr_cons_illum_flag {flag}\n"
                 f"_pd_instr_cons_illum_len 15\n{rest}", encoding="utf-8")
    _, slit, found = _read(p)
    assert bool(found) is said
    assert slit == ({"divergence_slit": "automatic", "irradiated_length_mm": "15.0"}
                    if said else {})


def test_a_udf_slit_is_read_by_its_word(tmp_path):
    fixed = write_udf(tmp_path / "f.udf", [40, 41, 39])
    assert _read(fixed)[1:] == ({"divergence_slit": "fixed"}, [])
    auto = tmp_path / "a.udf"
    auto.write_text(fixed.read_text(encoding="latin-1").replace(
        "DivergenceSlit,Fixed", "DivergenceSlit,Automatic"), encoding="latin-1")
    _, slit, found = _read(auto)
    assert slit == {"divergence_slit": "automatic"} and len(found) == 1


def test_a_file_that_states_no_slit_says_nothing(tmp_path):
    p = write_uxd(tmp_path / "n.uxd", [dict(
        drive="COUPLED", marker="_COUNTS", steptime=1.0, stepsize=0.02,
        start=10.0, rows=[(c,) for c in (40, 41, 39)])])
    assert _read(p)[1:] == ({}, [])
