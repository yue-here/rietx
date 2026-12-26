"""A writer's ``strict=False``, and the mappings that made refusals exact (WP-2378).

The maintainer's ruling of 2026-12-17: an export for another program writes
the file "just without those settings (closest equivalent offered)", after
saying which. ``strict=True`` stays the default for a Python caller.
"""

import math
from functools import partial

import numpy as np
import pytest

import rietx as rx
from rietx.io.instrument_profile import write_gsas_prm
from rietx.io.projects import write_fullprof_pcr, write_topas_inp
from rietx.io.projects.export_loss import (
    CODE,
    CODE_NOT_WRITTEN,
    CODE_READ_BACK,
    collecting,
)
from rietx.io.projects.fullprof import from_structure, read_fullprof_pcr
from tests.test_projects_fullprof import _cubic, _xray


def _changed(diagnostics, level="warning"):
    return [d for d in diagnostics if d.code == CODE and d.level == level]


def _pattern():
    from rietx.schemas.pattern import PatternData
    tt = np.arange(20.0, 60.0, 0.02)
    return PatternData(two_theta=tt, intensity=np.full_like(tt, 100.0))


# --- the likeliest misuse ---------------------------------------------------

@pytest.mark.parametrize("write", ["fullprof", "topas", "gsas_prm", "gsas2_instprm"])
def test_strict_false_without_a_diagnostics_list_is_refused_before_writing(
        tmp_path, write):
    """A file that silently lacks a setting reads as a faithful export, so
    ``strict=False`` needs somewhere to say what changed (Rule 4)."""
    target = tmp_path / "out"
    with pytest.raises(ValueError, match=r"Pass diagnostics=\[\]"):
        if write == "fullprof":
            write_fullprof_pcr(_cubic("Mn"), target, instrument=_xray(1.54),
                               strict=False)
        elif write == "topas":
            write_topas_inp(_cubic("Mn"), target, instrument=_xray(1.54),
                            pattern=_pattern(), strict=False)
        elif write == "gsas_prm":
            write_gsas_prm(_xray(1.54), target, strict=False)
        else:
            rx.write_gsas2_instprm(_xray(1.54), target, strict=False)
    assert not target.exists()


def test_the_default_still_refuses(tmp_path):
    inst = _xray(1.54)
    inst.profile.shape = "voigt"
    with pytest.raises(ValueError, match="FullProf has no exact Voigt"):
        write_fullprof_pcr(_cubic("Mn"), tmp_path / "a.pcr", instrument=inst)


# --- FullProf: exact mappings, each with the derivation that licenses it ----

def test_displacement_and_transparency_are_fullprofs_sycos_and_sysin(tmp_path):
    """SyCos·cosθ and SySin·sin2θ (degrees, manual pp. 56 and 83) are rietx's
    own shifts (``model.corrections``) at every angle; read back by the
    reader. Measured against FullProf 8.20 at the comparison floor."""
    from rietx.model.corrections import displacement_shift_deg, transparency_shift_deg
    inst = _xray(1.54)
    inst.geometry.sample_displacement.value = 0.05
    inst.geometry.sample_transparency.value = 0.002
    inst.geometry.goniometer_radius_mm = 240.0
    d = []
    write_fullprof_pcr(_cubic("Mn"), tmp_path / "a.pcr", instrument=inst,
                       diagnostics=d)
    assert _changed(d) == []
    shifts = read_fullprof_pcr(tmp_path / "a.pcr").zero_shift
    sycos, sysin = shifts["sycos"].value, shifts["sysin"].value
    tt = np.linspace(5.0, 150.0, 30)
    assert np.allclose(sycos * np.cos(np.radians(tt / 2)),
                       displacement_shift_deg(tt / 2, 0.05, 240.0), rtol=1e-12)
    assert np.allclose(sysin * np.sin(np.radians(tt)),
                       transparency_shift_deg(tt, 0.002), rtol=1e-12)


@pytest.mark.parametrize("k", [0.99, 0.3, 0.7])
def test_a_polarised_beam_is_fullprofs_ilo_3(tmp_path, k):
    """FullProf's eq. 3.26 with K' = Rpolarz under Ilo = 3 against rietx's
    Lp: the ratio is the same constant at every angle, which the scale takes."""
    from rietx.model.corrections import lorentz_polarization
    inst = _xray(1.54, polarization=rx.Parameter(value=k, min=0.0, max=1.0))
    write_fullprof_pcr(_cubic("Mn"), tmp_path / "a.pcr", instrument=inst)
    model = read_fullprof_pcr(tmp_path / "a.pcr")
    assert model.control["ilo"] == 3
    kp, cthm = model.pattern["rpolarz"], model.pattern["cthm"]
    tt = np.radians(np.linspace(5.0, 150.0, 30))
    th = tt / 2
    fullprof = (1 - kp + kp * cthm * np.cos(tt) ** 2) / (2 * np.sin(th) ** 2 * np.cos(th))
    ratio = lorentz_polarization(np.degrees(tt), k) / fullprof
    assert np.allclose(ratio, ratio[0], rtol=1e-12)


def test_an_unpolarised_beam_is_written_as_before():
    text = from_structure(_cubic("Mn"), instrument=_xray(1.54))
    assert text.splitlines()[1].split()[9] == "0"           # Ilo
    assert text.splitlines()[3].split()[8] == "0.0"         # Rpolarz


def test_march_dollase_is_written_and_reads_back(tmp_path):
    """Nor = 1, Pref1 = r along Pr1 Pr2 Pr3: the mapping the reader makes and
    test_projects_fullprof_flags measured against FullProf 8.20."""
    st = _cubic("Mn")
    st.phases[0].preferred_orientation = rx.PreferredOrientation(
        axis=(1, 1, 0), r=rx.Parameter(value=0.8))
    write_fullprof_pcr(st, tmp_path / "a.pcr", instrument=_xray(1.54))
    back = rx.read_project_model(tmp_path / "a.pcr").to_structure()
    po = back.phases[0].preferred_orientation
    assert tuple(po.axis) == (1, 1, 0) and po.r.value == 0.8


# --- FullProf: what strict=False writes and names -----------------------------

def test_axial_divergence_is_written_as_s_l_d_l_and_named(tmp_path):
    """The same Finger-Cox-Jephcoat model computed differently (3.6 % of the
    strongest peak, measured), so a closest equivalent: refused strict."""
    inst = _xray(1.54)
    inst.geometry.axial_sl.value, inst.geometry.axial_hl.value = 0.03, 0.02
    with pytest.raises(ValueError, match="axial divergence"):
        from_structure(_cubic("Mn"), instrument=inst)
    d = []
    text = from_structure(_cubic("Mn"), instrument=inst, diagnostics=d, strict=False)
    assert [x.where for x in _changed(d)] == [["instrument.geometry.axial_sl"]]
    lines = text.splitlines()
    assert lines[3].split()[7] == "180.0"                    # AsyLim
    asym = next(line for line in reversed(lines)
                if len(line.split()) == 8 and line.split()[6] != "0.0")
    assert asym.split()[6:] == ["0.03", "0.02"]


@pytest.mark.parametrize("change, where, level", [
    (lambda st, i: setattr(i.profile, "shape", "voigt"), "instrument.profile.shape", "warning"),
    (lambda st, i: setattr(st.phases[0], "extinction", rx.Parameter(value=50.0, min=0.0)),
     "phases.0.extinction", "warning"),
    (lambda st, i: setattr(st.phases[0].atoms[0].occ, "value", 0.5),
     "phases.0.atoms.A0.occ", "info"),
    (lambda st, i: setattr(i.geometry, "mu_t", 0.4), "instrument.geometry", "warning"),
    (lambda st, i: setattr(i, "zero_shift", rx.Parameter(value=0.01)),
     "instrument.zero_shift", "warning"),
    (lambda st, i: setattr(i.geometry.capillary_offset_along_beam, "value", 0.1),
     "instrument.geometry.capillary_offset_along_beam", "warning"),
    (lambda st, i: setattr(i.source, "dispersion", None),
     "instrument.source.dispersion", "info"),
])
def test_each_setting_fullprof_cannot_state_is_named(change, where, level):
    st, inst = _cubic("Mn"), _xray(1.54)
    if where.startswith("instrument.geometry.capillary"):
        inst.geometry.kind, inst.geometry.goniometer_radius_mm = "debye_scherrer", 200.0
    change(st, inst)
    with pytest.raises(ValueError):
        from_structure(st, instrument=inst)
    d = []
    from_structure(st, instrument=inst, diagnostics=d, strict=False)
    # a different pattern is EXPORT_SETTING_CHANGED (warning); the same
    # pattern that rietx's reader refuses back is EXPORT_NOT_READ_BACK (info)
    code = CODE if level == "warning" else CODE_READ_BACK
    named = [x for x in d if x.code in (CODE, CODE_READ_BACK)]
    assert [(x.where, x.code, x.level) for x in named] == [([where], code, level)], named


def test_a_partial_occupancy_is_fullprofs_occ_times_m_over_m():
    st = _cubic("Mn")
    st.phases[0].atoms[0].occ.value = 0.5
    text = from_structure(st, instrument=_xray(1.54), diagnostics=[], strict=False)
    atom = next(line for line in text.splitlines() if line.startswith("A0 "))
    # A0 at the origin of Pm-3m: m = 1 of M = 48, so Occ = 0.5/48
    assert float(atom.split()[-1]) == pytest.approx(0.5 / 48)


# --- TOPAS and GSAS -------------------------------------------------------------

def test_topas_states_transparency_as_a_th2_offset_equation(tmp_path):
    """rietx's -t·sin2θ rad in the displacement line's measured form."""
    inst = _xray(1.54)
    inst.geometry.sample_transparency.value = 0.002
    d = []
    write_topas_inp(_cubic("Mn"), tmp_path / "a.inp", instrument=inst,
                    pattern=_pattern(), diagnostics=d)
    text = (tmp_path / "a.inp").read_text(encoding="utf-8")
    assert "th2_offset = -Rad*(0.002)*Sin(2*Th);" in text
    assert _changed(d) == []


def test_topas_names_what_it_leaves_out(tmp_path):
    inst = _xray(1.54, polarization=rx.Parameter(value=0.3, min=0.0, max=1.0))
    inst.geometry.mu_t = 0.4
    with pytest.raises(ValueError, match="LP_Factor|mu_t"):
        write_topas_inp(_cubic("Mn"), tmp_path / "a.inp", instrument=inst,
                        pattern=_pattern())
    d = []
    write_topas_inp(_cubic("Mn"), tmp_path / "a.inp", instrument=inst,
                    pattern=_pattern(), diagnostics=d, strict=False)
    assert sorted(x.where[0] for x in _changed(d)) == [
        "instrument.geometry.mu_t", "instrument.source.polarization"]
    assert "LP_Factor(0)" in (tmp_path / "a.inp").read_text(encoding="utf-8")   # K = 1/2


def test_gsas_states_the_zero_shift_in_centidegrees_and_says_so(tmp_path):
    inst = _xray(1.54)
    inst.zero_shift.value = 0.012
    with pytest.raises(ValueError, match="ICONS' ZERO"):
        write_gsas_prm(inst, tmp_path / "a.prm")
    d = []
    write_gsas_prm(inst, tmp_path / "a.prm", diagnostics=d, strict=False)
    assert [x.where for x in _changed(d)] == [["instrument.zero_shift"]]
    icons = next(line for line in (tmp_path / "a.prm").read_text(encoding="latin-1").splitlines()
                 if "ICONS" in line)
    # GSAS-II reads columns 21-30 of the payload over 100 (GSASIIfiles.py)
    assert float(icons[12:][20:30]) / 100.0 == pytest.approx(0.012)
    assert math.isfinite(float(icons[12:][20:30]))


@pytest.mark.parametrize("wavelengths, picked", [(1, "Debye-Scherrer"),
                                                 (2, "Bragg-Brentano")])
def test_gsas2_leaves_an_unstated_geometry_out_and_names_it(
        tmp_path, wavelengths, picked):
    """``Diff-type`` is the item GSAS-II fills in from the wavelength count
    when a file has none (``GSASIIfiles.py``, 5.8.4), so the note says which it
    will pick. The rest of the file is the one a stated geometry gives."""
    inst = _xray(1.54)
    if wavelengths == 2:
        inst.source.lines.append(rx.EmissionLine(
            wavelength=1.544, weight=rx.Parameter(value=0.5, min=0.0, max=2.0)))
    inst.geometry = rx.Geometry()
    assert inst.geometry.kind == "unstated"
    path = tmp_path / "a.instprm"
    with pytest.raises(ValueError, match="Set instrument.geometry.kind first"):
        rx.write_gsas2_instprm(inst, path)
    assert not path.exists()

    d = []
    with collecting() as losses:
        rx.write_gsas2_instprm(inst, path, diagnostics=d, strict=False)
    [note] = _changed(d)
    assert note.where == ["instrument.geometry.kind"] and picked in note.message
    assert [(x.setting, x.instead) for x in losses if x.setting == "Geometry"] == [
        ("Geometry", f"GSAS-II reads {picked}")]
    text = path.read_text(encoding="utf-8")
    assert "Diff-type" not in text
    assert rx.read_gsas2_instprm(path).geometry.kind == "unstated"

    inst.geometry = rx.Geometry(kind="debye_scherrer")
    rx.write_gsas2_instprm(inst, path)
    assert [ln for ln in path.read_text(encoding="utf-8").splitlines()
            if not ln.startswith("Diff-type")] == text.splitlines()


def test_gsas2_still_refuses_a_transmission_plate_under_strict_false(tmp_path):
    """Its geometry is stated, and either ``Diff-type`` would contradict it."""
    inst = rx.Instrument.flat_plate_transmission()
    with pytest.raises(ValueError, match="Diff-type"):
        rx.write_gsas2_instprm(inst, tmp_path / "a.instprm", diagnostics=[],
                               strict=False)


def test_an_anisotropic_site_is_written_as_its_equivalent_biso():
    """An anisotropic site's closest FullProf statement is B = 8π²·U(eq)."""
    from rietx.crystallography.adp import u_equivalent
    from rietx.schemas.structure import AnisoU

    st = _cubic("Mn")
    # Pm-3m at the origin: U11 = U22 = U33, no off-diagonal
    u6 = (0.012, 0.012, 0.012, 0.0, 0.0, 0.0)
    st.phases[0].atoms[0].aniso = AnisoU.from_values(u6)
    with pytest.raises(ValueError):
        from_structure(st, instrument=_xray(1.54))
    d = []
    text = from_structure(st, instrument=_xray(1.54), diagnostics=d, strict=False)
    assert [x.where for x in _changed(d)] == [["phases.0.atoms.A0.aniso"]]
    atom = next(line for line in text.splitlines() if line.startswith("A0 "))
    b = 8 * math.pi**2 * u_equivalent(u6, st.phases[0].cell.lengths_angles())
    assert float(atom.split()[5]) == pytest.approx(b, rel=1e-9)


def test_topas_states_no_lorentzian_strain_under_a_stephens_block(tmp_path):
    """rietx ignores lor_strain under a block, so the file states it as 0."""
    from rietx.schemas.structure import StephensStrain

    def written(block):
        st = _cubic("Mn")
        st.phases[0].lor_strain.value = 0.0371
        st.phases[0].microstrain = block
        write_topas_inp(st, tmp_path / "s.inp", instrument=_xray(1.54),
                        pattern=_pattern(), diagnostics=[], strict=False)
        return (tmp_path / "s.inp").read_text(encoding="utf-8")

    assert "0.0371" in written(None)
    assert "0.0371" not in written(StephensStrain.from_values([0.0] * 15))


def test_a_rhombohedral_phase_keeps_its_texture_axis_and_its_aniso_site(tmp_path):
    """Restated on hexagonal axes, a March-Dollase axis keeps its plane: (111)
    on rhombohedral axes is (003), so (001), on hexagonal ones. Under
    strict=False an anisotropic site becomes its B(eq) before the restatement,
    which cannot rotate a tensor."""
    from rietx.schemas.structure import AnisoU
    from tests.test_projects_fullprof import _corundum_type

    phase = _corundum_type("R -3 c:R", 5.4226, 55.2757)
    phase.preferred_orientation = rx.PreferredOrientation(
        axis=(1, 1, 1), r=rx.Parameter(value=0.8, min=0.01))
    out = tmp_path / "r.pcr"
    write_fullprof_pcr(rx.Structure(phases=[phase]), out, diagnostics=[])
    from rietx.io.projects.fullprof import to_structure
    back = to_structure(read_fullprof_pcr(out)).phases[0]
    assert tuple(back.preferred_orientation.axis) == (0, 0, 1)
    phase.atoms[0].biso.vary = False
    phase.atoms[0].aniso = AnisoU.from_values((0.01, 0.01, 0.01, 0.002, 0.002, 0.002))
    with pytest.raises(ValueError):
        write_fullprof_pcr(rx.Structure(phases=[phase]), out)
    d = []
    write_fullprof_pcr(rx.Structure(phases=[phase]), out, diagnostics=d, strict=False)
    assert ["phases.0.atoms.M1.aniso"] in [x.where for x in _changed(d)]


# --- the export dialog's compact form (WP-2378) -------------------------------

def test_a_lost_setting_is_recorded_for_the_dialog_only_while_collecting():
    """The dialog's line rides beside the diagnostic, recorded only inside
    ``collecting``, so a Python caller's diagnostics are all it gets."""
    from rietx.io.projects.export_loss import Loss, collecting, setting_changed

    notes: list = []
    setting_changed(False, notes, "refused", where="instrument.profile.shape",
                    message="m", setting="Exact Voigt peak shape",
                    instead="as TCH pseudo-Voigt")
    with collecting() as losses:
        setting_changed(False, notes, "refused", where="instrument.profile.shape",
                        message="m", setting="Exact Voigt peak shape",
                        instead="as TCH pseudo-Voigt")
        # exact for the other program, declined only by rietx's reader: no line
        setting_changed(False, notes, "refused", where="phases.0.atoms.Fe1.occ",
                        message="m", level="info")
    assert losses == [Loss(("instrument.profile.shape",), "Exact Voigt peak shape",
                           "as TCH pseudo-Voigt")]
    assert [n.code for n in notes] == [CODE, CODE, CODE_READ_BACK]


def test_a_lost_setting_names_itself_for_the_dialog():
    """A warning without its dialog words is a programming error, raised at
    the site rather than leaving the dialog's list short."""
    from rietx.io.projects.export_loss import setting_changed

    with pytest.raises(TypeError, match="setting="):
        setting_changed(False, [], "refused", where="instrument.background",
                        message="m")


@pytest.mark.parametrize("change", [
    lambda g: setattr(g, "thickness_mm", 0.5),
    lambda g: (setattr(g, "kind", "debye_scherrer"),
               setattr(g, "capillary_radius_mm", 0.25)),
], ids=["thickness", "capillary radius"])
def test_topas_refuses_the_absorption_rietx_infers(tmp_path, change):
    """An absorption rietx applies with no µR or µt stated changes the pattern
    as a stated one does, so the default refuses it too (WP-1911), as
    ``write_fullprof_pcr`` already did. The refusal says how to go on."""
    inst = _xray(1.54)
    change(inst.geometry)
    with pytest.raises(ValueError, match=r"Set instrument\.geometry\.\w+ to "
                                         r"(0|None) to .* or pass strict=False"):
        write_topas_inp(_cubic("Mn"), tmp_path / "a.inp", instrument=inst,
                        pattern=_pattern(), diagnostics=[])
    assert not (tmp_path / "a.inp").exists()
    d = []
    write_topas_inp(_cubic("Mn"), tmp_path / "b.inp", instrument=inst,
                    pattern=_pattern(), diagnostics=d, strict=False)
    assert [x.message for x in _changed(d)] == [
        "Absorption correction. The file states none."]


@pytest.mark.parametrize("name, value", [
    ("mu_t", None), ("mu_t", 0.0), ("mu_t", 0.4), ("thickness_mm", 0.5)])
def test_topas_refuses_a_transmission_plates_factor_with_its_size(tmp_path, name, value):
    """That geometry always applies sec(theta) (ITC C Table 6.3.3.1 (3a)), so it
    is refused as any other absorption is, and as ``write_fullprof_pcr`` does.
    Nothing switches it off, so the one way on is ``strict=False``, and clearing a
    stated absorption is not offered. The size is the factor's own ratio over the
    fitted range."""
    inst = _xray(1.54)
    inst.geometry.kind = "flat_plate_transmission"
    setattr(inst.geometry, name, value)
    pattern = _pattern()
    tt = pattern.tt()
    size = (np.cos(np.radians(tt[0] / 2)) / np.cos(np.radians(tt[-1] / 2)))
    size = f"by a factor of {size:.3g} over"
    with pytest.raises(ValueError, match=f"{size} .* Pass strict=False with "
                                         r"diagnostics=\[\]") as refusal:
        write_topas_inp(_cubic("Mn"), tmp_path / "a.inp", instrument=inst,
                        pattern=pattern, diagnostics=[])
    assert "to None" not in str(refusal.value)
    assert not (tmp_path / "a.inp").exists()
    d = []
    with collecting() as losses:
        write_topas_inp(_cubic("Mn"), tmp_path / "b.inp", instrument=inst,
                        pattern=pattern, diagnostics=d, strict=False)
    (note,) = _changed(d)
    # B comes out low without sec(theta) alone; an absorption acts against it
    alone = not value
    assert ("too low" in str(refusal.value)) is alone
    assert note.where == [f"instrument.geometry.{'kind' if alone else name}"]
    assert ("cos(theta)" in note.message and size in note.message) is alone
    assert [x.setting for x in losses] == ["Absorption correction"]
    assert (tmp_path / "b.inp").exists()


# --- what a file leaves out at either strict (WP-1911, #2582) ---------------

def _not_written(diagnostics):
    return [d for d in diagnostics if d.code == CODE_NOT_WRITTEN]


def _backgrounds():
    return {
        "chebyshev": rx.BackgroundChebyshev.with_terms(4),
        "pspline": rx.BackgroundPSpline.for_range(10.0, 100.0),
        "fixed": rx.BackgroundFixedPlusChebyshev(
            fixed_two_theta=[10.0, 100.0], fixed_intensity=[200.0, 300.0]),
    }


@pytest.mark.parametrize("strict", [True, False])
@pytest.mark.parametrize("kind", ["chebyshev", "pspline", "fixed"])
def test_fullprof_names_the_background_it_replaces(kind, strict):
    """The file holds two points at height 10 with codeword 0, so FullProf
    neither has the background nor refines one. The bytes are what they were.
    Freeing the two heights would give one straight line, so it is not offered."""
    inst = _xray(1.54)
    inst.background = _backgrounds()[kind]
    d = []
    text = from_structure(_cubic("Mn"), instrument=inst, diagnostics=d, strict=strict)
    (note,) = _not_written(d)
    assert note.level == "warning"
    assert note.where == ["instrument.background"]
    assert "does not state the background" in note.message
    assert "two points at height 10" in note.message
    assert "held" in note.message
    assert "polynomials" in note.suggestion and "free" not in note.suggestion
    assert "5.0 10.0 0.0\n155.0 10.0 0.0\n" in text
    if strict:  # strict=False requires the list
        assert text == from_structure(_cubic("Mn"), instrument=inst)


@pytest.mark.parametrize("strict", [True, False])
def test_fullprof_names_no_background_where_none_is_lost(strict):
    """A manual background's points are in the file, and a call with no
    instrument gave the writer no background to lose."""
    inst = _xray(1.54)
    inst.background = rx.BackgroundManual(
        two_theta=[10.0, 100.0], curve="linear",
        heights=[rx.Parameter(value=9.0), rx.Parameter(value=8.0)])
    for instrument in (inst, None):
        d = []
        from_structure(_cubic("Mn"), instrument=instrument, diagnostics=d,
                       strict=strict)
        assert _not_written(d) == []


def _stephens(**values):
    return rx.StephensStrain(**{k: rx.Parameter(value=v) for k, v in values.items()})


@pytest.mark.parametrize("fields, words, where, dialog", [
    ({"lor_size": 0.1}, "sample broadening (Lorentzian size 0.1 deg 2θ)", ["lor_size"],
     "Sample broadening"),
    ({"lor_size": 1e-9, "lor_strain": 0.3},
     "sample broadening (Lorentzian size 1e-09, strain 0.3 deg 2θ)",
     ["lor_size", "lor_strain"], "Sample broadening"),
    ({"lor_strain": 0.1}, "sample broadening (Lorentzian strain 0.1 deg 2θ)",
     ["lor_strain"], "Sample broadening"),
    ({"lor_size": 0.1, "gauss_size": 0.01},
     "sample broadening (Lorentzian size 0.1 deg 2θ; "
     "Gaussian size 0.01 deg² 2θ)",
     ["lor_size", "gauss_size"], "Sample broadening"),
    ({"gauss_strain": 0.01}, "sample broadening (Gaussian strain 0.01 deg² 2θ)",
     ["gauss_strain"], "Sample broadening"),
    # the block replaces lor_strain, whose stored value rietx ignores
    ({"microstrain": _stephens(s400=1.0, s040=1.0, s004=1.0), "lor_strain": 0.1},
     "sample broadening (anisotropic strain)",
     ["microstrain.s400", "microstrain.s040", "microstrain.s004"],
     "Sample broadening"),
    ({"preferred_orientation": rx.PreferredOrientation(
        axis=(0, 0, 1), r=rx.Parameter(value=0.8))},
     "preferred orientation (r = 0.8)", ["preferred_orientation.r"],
     "Preferred orientation"),
    # near its off state, r still reads as away from 1
    ({"preferred_orientation": rx.PreferredOrientation(
        axis=(0, 0, 1), r=rx.Parameter(value=0.9998))},
     "preferred orientation (r = 0.9998)", ["preferred_orientation.r"],
     "Preferred orientation"),
    ({"preferred_orientation": rx.PreferredOrientation(
        axis=(0, 0, 1), r=rx.Parameter(value=0.9999999))},
     "preferred orientation (r = 0.9999999)", ["preferred_orientation.r"],
     "Preferred orientation"),
    ({"texture": rx.SphericalHarmonicTexture(order=4, coefficients={
        "c4_1": rx.Parameter(value=0.3)})},
     "texture", ["texture.c4_1"], "Spherical-harmonics texture"),
    ({"extinction": 0.5}, "extinction (0.5 µm²)", ["extinction"], "Extinction"),
])
def test_gsas_names_each_term_it_drops(tmp_path, fields, words, where, dialog):
    """The file is the one a phase without the term writes. GSAS keeps a
    texture on the phase (``gsas._unwritten_terms`` cites it: ``CRSp  OD`` records) and the
    others with a histogram, so the reason differs."""
    fields = {k: rx.Parameter(value=v) if isinstance(v, float) else v
              for k, v in fields.items()}
    d = []
    with collecting() as losses:
        rx.write_gsas_exp(_cubic("Mn", **fields), tmp_path / "a.EXP", diagnostics=d)
    (note,) = _not_written(d)
    assert note.level == "warning"
    assert sorted(note.where) == sorted(f"phases.0.{w}" for w in where)
    assert note.message.startswith(f"The .EXP does not state the {words} of 'syn'. ")
    assert ("with a histogram" in note.message) == (words != "texture")
    assert ("texture records" in note.message) == (words == "texture")
    assert "GSAS" in note.suggestion
    assert dialog in [loss.setting for loss in losses]
    rx.write_gsas_exp(_cubic("Mn"), tmp_path / "b.EXP")
    assert (tmp_path / "a.EXP").read_bytes() == (tmp_path / "b.EXP").read_bytes()


def test_gsas_names_every_term_of_every_phase_in_one_note(tmp_path):
    first, second = _cubic("Mn", extinction=rx.Parameter(value=0.5)), _cubic("Fe")
    first.phases[0].lor_size.value = 0.1
    second.phases[0].name = "other"
    second.phases[0].gauss_size.value = 0.01
    second.phases[0].texture = rx.SphericalHarmonicTexture(
        order=4, coefficients={"c4_1": rx.Parameter(value=0.3)})
    d = []
    rx.write_gsas_exp(rx.Structure(phases=first.phases + second.phases),
                      tmp_path / "a.EXP", diagnostics=d)
    (note,) = _not_written(d)
    assert note.where == ["phases.0.lor_size", "phases.0.extinction",
                          "phases.1.gauss_size", "phases.1.texture.c4_1"]
    assert ("the sample broadening (Lorentzian size 0.1 deg 2θ) and extinction "
            "(0.5 µm²) of 'syn'; the sample broadening (Gaussian size 0.01 deg² 2θ) "
            "and texture of 'other'. GSAS keeps the sample broadening and "
            "extinction with a histogram" in note.message)


@pytest.mark.parametrize("phase", [
    {},
    {"preferred_orientation": rx.PreferredOrientation(axis=(0, 0, 1))},
    {"texture": rx.SphericalHarmonicTexture(order=4)},
    {"texture": rx.SphericalHarmonicTexture(order=4, coefficients={
        "c4_1": rx.Parameter(value=0.0)})},
    {"extinction": rx.Parameter(value=0.0)},
])
def test_gsas_names_nothing_at_every_terms_off_state(tmp_path, phase):
    """r = 1, a texture whose coefficients are 0 and an extinction of 0 each
    compute as if the block were absent, so the file loses nothing."""
    d = []
    with collecting() as losses:
        rx.write_gsas_exp(_cubic("Mn", **phase), tmp_path / "a.EXP", diagnostics=d)
    assert _not_written(d) == []
    assert [loss.setting for loss in losses] == ["Phase scale"]


def test_the_gsas2_instrument_file_stays_silent_on_the_background(tmp_path):
    """No ``.instprm`` holds one, for any model (WP-2006 § Rulings 9)."""
    d = []
    rx.write_gsas2_instprm(_xray(1.54), tmp_path / "a.instprm", diagnostics=d)
    assert _not_written(d) == []
    assert not any("background" in n.message for n in d)


# --- a phase fitted without a structure (WP-1911) -----------------------------

def _written(program, structure, diagnostics=None, strict=False):
    """The file ``program``'s writer makes of ``structure``."""
    from rietx.io.projects import gsas, gsas2, topas

    diagnostics = [] if diagnostics is None else diagnostics
    if program == "fullprof":
        return from_structure(structure, instrument=_xray(1.54),
                              diagnostics=diagnostics, strict=strict)
    if program == "gsas2":
        return gsas2.from_structure(structure, diagnostics=diagnostics)
    if program == "topas":
        return topas.from_structure(structure, diagnostics=diagnostics)
    if program == "topas with instrument":
        return _written_instrument(program, _xray(1.54), diagnostics, strict,
                                   structure=structure)
    return gsas.from_structure(structure, diagnostics=diagnostics)


def _free_notes(diagnostics):
    return [n for n in diagnostics if n.where and n.where[0].endswith(".intensities")]


def _extracted():
    from rietx.schemas.structure import ExtractedIntensities
    return ExtractedIntensities(hkl=[(1, 0, 0)], f_squared=[1.0])


@pytest.mark.parametrize("program, name, code, advice", [
    ("fullprof", "FullProf", CODE_NOT_WRITTEN, "Jbt = 3"),
    ("gsas", "GSAS", CODE_NOT_WRITTEN, "no meaningful weight fraction"),
    ("gsas2", "GSAS-II", "GSAS2_CIF_FIELD_NOT_WRITTEN", "no meaningful weight fraction"),
    ("topas", "TOPAS", "TOPAS_FIELD_NOT_WRITTEN", "hkl_Is")])
def test_a_phase_fitted_without_a_structure_is_named(program, name, code, advice):
    """Its atoms go out as if the fit had used them, and the other program
    computes the peak intensities from them. Each mark has its own note, since
    ``"pawley"`` refines the intensities and ``"extracted"`` holds them to reach
    a weight fraction: advice to free them would undo the second. A phase with
    only the placeholder atom is refused before this
    (``tests/test_cell_only_phase.py``)."""
    marked = _cubic("Mn", intensities="pawley").phases[0]
    table = _cubic("Mn", intensities="extracted",
                   extracted_intensities=_extracted()).phases[0]
    table.name = "table"
    fitted = _cubic("Mn").phases[0]
    fitted.name = "fitted"
    d = []
    with collecting() as losses:
        _written(program, rx.Structure(phases=[fitted, marked, table]), d)
    pawley, held = _free_notes(d)
    assert pawley.where == ["phases.1.intensities"]
    assert held.where == ["phases.2.intensities"]
    assert "of 'syn', which rietx fits without a structure. " in pawley.message
    assert "of 'table', which rietx holds as |F|² extracted" in held.message
    for note in (pawley, held):
        assert note.code == code
        assert f"{name} computes them from the atoms in the file" in note.message
        assert name in note.suggestion
    assert "check the phase's atoms" in pawley.suggestion
    assert "fit the phase without a structure there too" in pawley.suggestion
    # never the mode that frees the intensities
    assert "Jbt = 2" not in held.suggestion and " too" not in held.suggestion
    assert "Le Bail" not in held.suggestion and "Pawley" not in held.suggestion
    assert advice in held.suggestion
    assert ("Peak intensities", "computed from the atoms") in [
        (loss.setting, loss.instead) for loss in losses]


@pytest.mark.parametrize("program", ["fullprof", "gsas", "gsas2", "topas"])
def test_a_phase_with_a_structure_of_its_own_is_not_named(program):
    """One carbon at the origin under its own label is a structure."""
    d = []
    _written(program, _cubic("C"), d)
    assert _free_notes(d) == []


# --- every field of a phase, by what each writer does with it (WP-1911) -------

def _p(value, **kw):
    return rx.Parameter(value=value, **kw)


def _stub(**fields):
    """A record the writers refuse by its presence, before reading further."""
    from types import SimpleNamespace
    return SimpleNamespace(**fields)


def _magnetic():
    from tests.test_magnetic import _mnf2
    return _mnf2()


def _peak_equation():
    from rietx.schemas.peak_equation import PeakEquation
    return PeakEquation(target="lor_fwhm", expression="y*wavelength/cos(theta)",
                        coefficients={"y": _p(0.05)})


def _table():
    from rietx.schemas.peak_equation import Table1D
    return Table1D(nodes=[0.0, 1.0], values=[0.0, 1.0])


#: One edit per field of ``Phase``, away from its default, on ``_cubic("Mn")``.
_EDITS = {
    "name": lambda ph: {"name": "other"},
    "space_group": lambda ph: {"space_group": "P 4 3 2"},
    "symmetry_operations": lambda ph: {
        "space_group": "P m 1 1 [unnamed in 2a,b,c]",
        "symmetry_operations": ["x,y,z", "-x+1/4,y,z"]},
    "cell": lambda ph: {"cell": rx.Cell.cubic(4.1)},
    "atoms": lambda ph: {"atoms": _cubic("Mn", "O").phases[0].atoms},
    "scale": lambda ph: {"scale": _p(3.7)},
    "intensities": lambda ph: {"intensities": "pawley"},
    "extracted_intensities": lambda ph: {
        "intensities": "extracted", "extracted_intensities": _extracted()},
    "extinction": lambda ph: {"extinction": _p(0.5)},
    "preferred_orientation": lambda ph: {
        "preferred_orientation": rx.PreferredOrientation(axis=(0, 0, 1), r=_p(0.8))},
    "texture": lambda ph: {"texture": rx.SphericalHarmonicTexture(
        order=4, coefficients={"c4_1": _p(0.3)})},
    "lor_size": lambda ph: {"lor_size": _p(0.1)},
    "lor_strain": lambda ph: {"lor_strain": _p(0.1)},
    "gauss_size": lambda ph: {"gauss_size": _p(0.01)},
    "gauss_strain": lambda ph: {"gauss_strain": _p(0.01)},
    "magnetic_lor_size": lambda ph: {
        **dict(_magnetic()), "magnetic_lor_size": _p(0.1)},
    "magnetic_lor_strain": lambda ph: {
        **dict(_magnetic()), "magnetic_lor_strain": _p(0.1)},
    "microstrain": lambda ph: {
        "microstrain": _stephens(s400=1.0, s040=1.0, s004=1.0)},
    "particle_radius_um": lambda ph: {"particle_radius_um": 2.0},
    "formula_units": lambda ph: {"formula_units": 2},
    "propagation_vector": lambda ph: {"propagation_vector": ("0", "0", "1/2")},
    "magnetic_symmetry": lambda ph: dict(_magnetic()),
    "restraints": lambda ph: {"restraints": [rx.BondRestraint(
        atom_i=ph.atoms[0].label, atom_j=ph.atoms[0].label, target=4.0, sigma=0.01)]},
    "rigid_bodies": None,  # built below: a body places its own atoms
    "floating_origin": lambda ph: {"floating_origin": "hold"},
    "distortion_modes": lambda ph: {"distortion_modes": _stub(modes=[])},
    "peak_equations": lambda ph: {"peak_equations": [_peak_equation()]},
    "tables": lambda ph: {"tables": {"G": _table()}},
    "parent_cell": lambda ph: {"parent_cell": _stub(
        space_group="P m -3 m", transform="a,b,c", strain=[])},
}

_NOT_THE_PATTERN = "QPA reads it from the caller; it is no part of the pattern"

#: What a writer does with each field: "written"; "strict" (refused by default,
#: named and left out under ``strict=False``); "not read back" (refused by
#: default because rietx's own reader refuses the file, and written under
#: ``strict=False``); "named" (a diagnostic under the
#: field's path at either); "refused" at either; or a sentence saying why it is
#: silent.
_NO_WIDTH_IN_A_CIF = "a phase CIF states no width, for any model (its docstring)"
_FATES = {
    "fullprof": {
        **dict.fromkeys(("name", "space_group", "cell", "atoms", "scale",
                         "preferred_orientation", "lor_size", "lor_strain",
                         "gauss_size", "gauss_strain"), "written"),
        **dict.fromkeys(("extinction", "texture", "microstrain",
                         "peak_equations"), "strict"),
    },
    "gsas": {
        **dict.fromkeys(("name", "space_group", "cell", "atoms"), "written"),
        **dict.fromkeys(("extinction", "texture", "microstrain",
                         "preferred_orientation", "lor_size", "lor_strain",
                         "gauss_size", "gauss_strain", "peak_equations"), "named"),
        "scale": "no .EXP written here holds one, for any model",
    },
    "gsas2": {
        **dict.fromkeys(("name", "space_group", "cell", "atoms"), "written"),
        **dict.fromkeys(("extinction", "texture", "microstrain",
                         "preferred_orientation", "peak_equations"), "named"),
        **dict.fromkeys(("lor_size", "lor_strain", "gauss_size", "gauss_strain"),
                        _NO_WIDTH_IN_A_CIF),
        "scale": "a phase CIF states none, for any model (its docstring)",
    },
    "topas": {
        **dict.fromkeys(("name", "space_group", "cell", "atoms", "scale",
                         "preferred_orientation", "lor_size", "lor_strain",
                         "gauss_size", "gauss_strain", "microstrain"), "written"),
        # extinction needs the radiation and a texture the geometry
        **dict.fromkeys(("extinction", "texture", "peak_equations"), "named"),
    },
    "topas with instrument": {
        **dict.fromkeys(("name", "space_group", "cell", "atoms", "scale",
                         "preferred_orientation", "lor_size", "lor_strain",
                         "gauss_size", "gauss_strain", "extinction", "texture"),
                        "written"),
        **dict.fromkeys(("microstrain", "peak_equations"), "strict"),
    },
}
for _fates in _FATES.values():
    _fates.update({
        # what a refinement may do, and intensities taken from elsewhere
        **dict.fromkeys(("intensities", "extracted_intensities", "restraints",
                         "rigid_bodies"), "named"),
        **dict.fromkeys(("symmetry_operations", "magnetic_lor_size",
                         "magnetic_lor_strain", "magnetic_symmetry",
                         "propagation_vector", "distortion_modes", "parent_cell"),
                        "refused"),
        **dict.fromkeys(("particle_radius_um", "formula_units"), _NOT_THE_PATTERN),
        "floating_origin": "it fixes the origin of rietx's own fit, and the "
                           "coordinates written are the same",
        "tables": "only a peak equation reads one, and a writer names that",
    })


def _edited(field):
    """``(before, after)``: the same structure with ``field`` changed."""
    if field == "rigid_bodies":
        from tests.test_rigid_body import Q_TRUE, body_structure
        after = body_structure(Q_TRUE)
        before = rx.Structure(phases=[
            after.phases[0].model_copy(update={"rigid_bodies": []})])
        return before, after
    before = _cubic("Mn")
    phase = before.phases[0]
    after = before.model_copy(update={
        "phases": [phase.model_copy(update=_EDITS[field](phase))]})
    return before, after


def test_every_field_of_a_phase_is_sorted_for_each_writer():
    """A new field of ``Phase`` fails here until somebody decides what each
    writer does with it."""
    fields = set(rx.Phase.model_fields)
    assert set(_EDITS) == fields
    for program, fates in _FATES.items():
        assert set(fates) == fields, program


@pytest.mark.parametrize("program", sorted(_FATES))
@pytest.mark.parametrize("field", sorted(_EDITS))
def test_a_writer_does_with_each_phase_field_what_the_table_says(program, field):
    """Measured on the file and the diagnostics, so no row can go stale."""
    before, after = _edited(field)
    _check_fate(_FATES[program][field], before, after, "phases.0.",
                lambda st, d, strict: _written(program, st, d, strict=strict))


def _check_fate(fate, before, after, prefix, write):
    d0 = []
    base = write(before, d0, False)
    if fate == "refused":
        for strict in (True, False):
            with pytest.raises(ValueError, match="cannot be written|refuses"):
                write(after, [], strict)
        return
    if fate in ("strict", "not read back"):
        with pytest.raises(ValueError):
            write(after, [], True)
    old = [(n.code, n.message) for n in d0]
    for strict in ((False,) if fate in ("strict", "not read back")
                   else (True, False)):
        d1 = []
        text = write(after, d1, strict)
        new = [n for n in d1 if (n.code, n.message) not in old]
        # a phase CIF's one note is about "phases", whichever phase it was
        named = any((path == "phases" or path.startswith(prefix.rstrip(".")))
                    and n.level == "warning"
                    for n in new for path in n.where)
        measured = "named" if named else "written" if text != base else "silent"
        want = {"strict": "named", "not read back": "written"}.get(fate, fate)
        if want in ("written", "named"):
            assert measured == want, [n.message for n in new]
        else:
            assert measured == "silent" and len(fate) > 20, new


# --- every field of an atom, the same way (WP-1911) --------------------------

_ATOM_EDITS = {
    "label": "Mn9", "species": "Fe", "x": 0.1, "y": 0.1, "z": 0.1, "occ": 0.5,
    "biso": 0.9, "aniso": rx.AnisoU.from_values([0.01, 0.01, 0.01, 0.0, 0.0, 0.0]),
    "disorder_assembly": "A", "disorder_group": "1",
}
_NO_DISORDER = "a label for who shares a site with whom; no intensity reads it"
_ATOM_FATES = {
    "fullprof": {"aniso": "strict", "occ": "not read back",
                 "disorder_assembly": _NO_DISORDER, "disorder_group": _NO_DISORDER},
    "gsas": {"aniso": "refused",
             "disorder_assembly": _NO_DISORDER, "disorder_group": _NO_DISORDER},
    "gsas2": {"disorder_assembly": "written", "disorder_group": "written"},
    "topas": {"disorder_assembly": _NO_DISORDER, "disorder_group": _NO_DISORDER},
    "topas with instrument": {"disorder_assembly": _NO_DISORDER,
                              "disorder_group": _NO_DISORDER},
}


def test_every_field_of_an_atom_is_sorted():
    """A moment is the magnetic phase's, which the phase table holds."""
    assert set(_ATOM_EDITS) == set(rx.Atom.model_fields) - {"moment"}


@pytest.mark.parametrize("program", sorted(_ATOM_FATES))
@pytest.mark.parametrize("field", sorted(_ATOM_EDITS))
def test_a_writer_does_with_each_atom_field_what_the_table_says(program, field):
    def structure(edited):
        # no symmetry, so a coordinate is the caller's to set
        st = _cubic("Mn")
        st.phases[0].space_group = "P 1"
        if edited:
            _set(field, _ATOM_EDITS[field])(st.phases[0].atoms[0])
        return st

    _check_fate(_ATOM_FATES[program].get(field, "written"), structure(False),
                structure(True), "phases.0.",
                lambda st, d, strict: _written(program, st, d, strict=strict))


# --- every field of an instrument, the same way (WP-1911) --------------------

def _set(path, value):
    def edit(inst):
        *owners, name = path.split(".")
        for part in owners:
            inst = inst[int(part)] if part.isdigit() else getattr(inst, part)
        old = getattr(inst, name)
        if isinstance(old, rx.Parameter):
            old.value = value
        else:
            setattr(inst, name, value)
    return edit


def _capillary(edit=lambda inst: None):
    def on_a_capillary(inst):
        inst.geometry.kind = "debye_scherrer"
        edit(inst)
    return on_a_capillary


def _second_line(inst):
    from rietx.schemas.instrument import EmissionLine
    inst.source.lines.append(EmissionLine(wavelength=_p(1.544), weight=_p(0.5)))


def _box(inst):
    inst.profile.box_a, inst.profile.box_b = _p(0.05), _p(0.05)


def _roughness():
    from rietx.schemas.instrument import RoughnessPitschke
    return RoughnessPitschke(c=_p(0.1), tau=_p(0.1))


def _hump():
    return rx.HumpComponent(position=_p(30.0), height=_p(5.0), fwhm=_p(4.0))


#: One edit per field of an ``Instrument``, away from ``_xray(1.54)``: the edit,
#: and the one the comparison starts from where that is not the plain instrument.
def _overspill(inst):
    # the opening first: a length without one is refused
    inst.geometry.divergence_slit_deg = 1.0
    inst.geometry.specimen_length_mm = 20.0


_INSTRUMENT_EDITS = {
    "source.lines": (_second_line, None),
    "source.polarization": (_set("source.polarization", 0.8), None),
    "source.dispersion": (_set("source.dispersion",
                               rx.Dispersion(overrides={"Mn": (-1.0, 2.0)})), None),
    "geometry.kind": (_capillary(), None),
    "geometry.goniometer_radius_mm": (_set("geometry.goniometer_radius_mm", 300.0),
                                      None),
    "geometry.surface_roughness": (
        lambda i: setattr(i.geometry, "surface_roughness", _roughness()), None),
    "geometry.sample_displacement": (_set("geometry.sample_displacement", 0.02), None),
    "geometry.sample_transparency": (_set("geometry.sample_transparency", 0.002), None),
    "geometry.capillary_offset_along_beam": (
        _capillary(_set("geometry.capillary_offset_along_beam", 0.1)), _capillary()),
    "geometry.capillary_offset_across_beam": (
        _capillary(_set("geometry.capillary_offset_across_beam", 0.1)), _capillary()),
    "geometry.axial_sl": (_set("geometry.axial_sl", 0.02), None),
    "geometry.axial_hl": (_set("geometry.axial_hl", 0.02), None),
    "geometry.mu_r": (_capillary(_set("geometry.mu_r", 0.5)), _capillary()),
    "geometry.capillary_radius_mm": (
        _capillary(_set("geometry.capillary_radius_mm", 0.3)), _capillary()),
    "geometry.divergence_slit": (_set("geometry.divergence_slit", "automatic"), None),
    "geometry.divergence_slit_deg": (_set("geometry.divergence_slit_deg", 1.0), None),
    "geometry.specimen_length_mm": (_overspill,
                                    _set("geometry.divergence_slit_deg", 1.0)),
    "geometry.mu_t": (_set("geometry.mu_t", 0.4), None),
    "geometry.thickness_mm": (_set("geometry.thickness_mm", 0.1), None),
    "geometry.packing_fraction": (_set("geometry.packing_fraction", 0.5), None),
    "zero_shift": (_set("zero_shift", 0.02), None),
    "profile.shape": (_set("profile.shape", "voigt"), None),
    **{f"profile.{k}": (_set(f"profile.{k}", v), None) for k, v in
       (("u", 0.01), ("v", -0.001), ("w", 0.02), ("x", 0.01), ("y", 0.01))},
    "profile.box_a": (_box, None),
    "profile.box_b": (_box, None),
    "background": (lambda i: setattr(
        i.background.coefficients[0], "value", 7.0), None),
    "extra_components": (_set("extra_components", [_hump()]), None),
    "peak_equations": (lambda i: setattr(i, "peak_equations", _peak_equations(
        "shift", "y*tan(theta)", y=0.1)), None),
    "tables": (_set("tables", {"G": _table()}), None),
}
#: A record about a record, not a setting.
_NO_SETTING = {"source.kind", "source.kbeta", "geometry", "profile", "source",
               "schema_version", "source.harmonics"}
_HEADER = "a file of str blocks alone; its header says this is not in it"
_NO_ITEM = "the format has no item for it, for any instrument (its docstring)"
_SAME_PATTERN = "rietx computes the same pattern with it and without it here"
_SLIT = "alone it corrects nothing; the specimen length that uses it is sorted"
_ABSORBING = "it says how thick a declared specimen is, and that specimen is refused"
_WIDTHS = tuple(f"profile.{k}" for k in "uvwxy")
_LEFT_OUT = ("geometry.surface_roughness", "geometry.capillary_offset_along_beam",
             "geometry.capillary_offset_across_beam", "geometry.mu_r",
             "geometry.capillary_radius_mm", "geometry.divergence_slit",
             "geometry.mu_t", "geometry.thickness_mm", "extra_components", "peak_equations")
_SHAPE = ("profile.shape", "profile.box_a", "profile.box_b")
_SHIFTS = ("geometry.sample_displacement", "geometry.sample_transparency")
_AXIAL = ("geometry.axial_sl", "geometry.axial_hl")
#: As ``_FATES``. A ``.prm`` and an ``.instprm`` leave a term out at either
#: ``strict``, so theirs are "named".
_INSTRUMENT_FATES = {
    "topas with instrument": {
        **dict.fromkeys((
            "source.lines", "source.polarization", "source.dispersion", *_SHIFTS,
            "geometry.goniometer_radius_mm", *_AXIAL, "zero_shift", *_WIDTHS,
            "background"), "written"),
        **dict.fromkeys((*_LEFT_OUT, *_SHAPE), "strict"),
        "geometry.kind": _SAME_PATTERN,
        "geometry.packing_fraction": _ABSORBING,
        "geometry.specimen_length_mm": "strict",
    },
    "topas without pattern": {
        **dict.fromkeys(("source.polarization", "source.dispersion", *_WIDTHS),
                        "written"),
        **dict.fromkeys((*_LEFT_OUT, *_SHIFTS, *_AXIAL, "zero_shift"), "named"),
        **dict.fromkeys(_SHAPE, "strict"),
        **dict.fromkeys(("source.lines", "background"), _HEADER),
        "geometry.goniometer_radius_mm": "only a displacement or the axial "
                                         "divergence uses it, and both are named",
        "geometry.kind": _SAME_PATTERN,
        "geometry.packing_fraction": _ABSORBING,
        "geometry.specimen_length_mm": "named",
    },
    "fullprof": {
        **dict.fromkeys(("source.lines", "source.polarization", *_SHIFTS, *_WIDTHS,
                         "geometry.specimen_length_mm"),
                        "written"),
        **dict.fromkeys((*_LEFT_OUT, *_SHAPE, *_AXIAL, "zero_shift"), "strict"),
        "source.dispersion": "not read back",
        "geometry.goniometer_radius_mm": "SyCos and SySin state the shift itself",
        "geometry.kind": _SAME_PATTERN,
        "geometry.packing_fraction": _ABSORBING,
        "background": "named for every fitted background, whatever its values",
    },
    "gsas prm": {
        **dict.fromkeys(("source.lines", "source.polarization", *_AXIAL, *_WIDTHS),
                        "written"),
        **dict.fromkeys((*_LEFT_OUT, *_SHAPE, *_SHIFTS, "source.dispersion",
                         "geometry.packing_fraction", "geometry.divergence_slit_deg",
                         "geometry.specimen_length_mm"), "named"),
        "zero_shift": "strict",
        **dict.fromkeys(("geometry.goniometer_radius_mm", "geometry.kind",
                         "background"), _NO_ITEM),
    },
    "gsas2 instprm": {
        **dict.fromkeys(("source.lines", "source.polarization", "zero_shift",
                         "geometry.goniometer_radius_mm", "geometry.kind", *_WIDTHS),
                        "written"),
        **dict.fromkeys((*_LEFT_OUT, *_SHAPE, *_SHIFTS, "source.dispersion",
                         "geometry.packing_fraction", *_AXIAL,
                         "geometry.divergence_slit_deg",
                         "geometry.specimen_length_mm"), "named"),
        "background": _NO_ITEM,
    },
}
for _fates in _INSTRUMENT_FATES.values():
    _fates["tables"] = "only a peak equation reads one, and a writer names that"
    _fates.setdefault("geometry.divergence_slit_deg", _SLIT)


def _written_instrument(program, inst, diagnostics, strict, structure=None):
    """The file (and the data beside it) ``program``'s writer makes."""
    import tempfile
    from pathlib import Path

    from rietx.io.instrument_profile import write_gsas_prm

    st = _cubic("Mn") if structure is None else structure
    kw = {"diagnostics": diagnostics, "strict": strict}
    write = {
        "topas with instrument": lambda f: write_topas_inp(
            st, f, instrument=inst, pattern=_pattern(), **kw),
        "topas without pattern": lambda f: write_topas_inp(st, f, instrument=inst, **kw),
        "fullprof": lambda f: write_fullprof_pcr(st, f, instrument=inst, **kw),
        "gsas prm": lambda f: write_gsas_prm(inst, f, **kw),
        "gsas2 instprm": lambda f: rx.write_gsas2_instprm(inst, f, **kw),
    }[program]
    with tempfile.TemporaryDirectory() as tmp:
        write(Path(tmp) / "a.txt")
        return {f.name: f.read_bytes() for f in Path(tmp).iterdir()}


def test_every_field_of_an_instrument_is_sorted_for_each_writer():
    """A new field of the instrument, its source, geometry or profile fails here
    until somebody decides what each writer does with it."""
    inst = _xray(1.54)
    fields = set(type(inst).model_fields)
    for part in ("source", "geometry", "profile"):
        fields |= {f"{part}.{n}" for n in type(getattr(inst, part)).model_fields}
    # a neutron source's harmonics are a field of its own class
    assert _NO_SETTING - {"source.harmonics"} <= fields
    assert set(_INSTRUMENT_EDITS) == fields - _NO_SETTING
    for program, fates in _INSTRUMENT_FATES.items():
        assert set(fates) == set(_INSTRUMENT_EDITS), program


@pytest.mark.parametrize("program", sorted(_INSTRUMENT_FATES))
@pytest.mark.parametrize("field", sorted(_INSTRUMENT_EDITS))
def test_a_writer_does_with_each_instrument_field_what_the_table_says(program, field):
    edit, start = _INSTRUMENT_EDITS[field]
    before, after = _xray(1.54), _xray(1.54)
    if start is not None:
        start(before)
    edit(after)
    _check_fate(_INSTRUMENT_FATES[program][field], before, after, "instrument",
                lambda i, d, strict: _written_instrument(program, i, d, strict))


@pytest.mark.parametrize("program, path", [("gsas", "lor_size"), ("gsas", "scale")])
def test_a_refine_flag_a_writer_drops_is_silent_on_purpose(program, path):
    """Below the field level: a `.EXP` holds no width and no scale for any
    model, and its docstring says so."""
    def phase(vary):
        st = _cubic("Mn")
        getattr(st.phases[0], path).vary = vary
        return st

    held, freed = [], []
    assert _written(program, phase(False), held) == _written(program, phase(True), freed)
    assert [n.message for n in held] == [n.message for n in freed]


# --- peak equations, constraints, flags and a file without its data (WP-1911) ----

def _peak_equations(target, expression, **coefficients):
    from rietx.schemas.peak_equation import PeakEquation
    return [PeakEquation(target=target, expression=expression,
                         coefficients={k: _p(v) for k, v in coefficients.items()})]


def _with_equation(owner):
    """``(structure, instrument)`` with one equation declared on ``owner``."""
    st, inst = _cubic("Mn"), _xray(1.54)
    if owner == "phase":
        st.phases[0].peak_equations = _peak_equations(
            "lor_fwhm", "y*tan(theta)", y=0.1)
    elif owner == "instrument":
        inst.peak_equations = _peak_equations("shift", "y*tan(theta)", y=0.1)
    return st, inst


_EQUATION_WRITERS = {
    "topas": lambda st, i, p, **kw: write_topas_inp(st, p, instrument=i,
                                                    pattern=_pattern(), **kw),
    "topas without pattern": lambda st, i, p, **kw: write_topas_inp(
        st, p, instrument=i, **kw),
    "fullprof": lambda st, i, p, **kw: write_fullprof_pcr(st, p, instrument=i, **kw),
}


@pytest.mark.parametrize("program, owner", [
    ("topas", "phase"), ("topas", "instrument"),
    ("topas without pattern", "phase"),
    ("fullprof", "phase"), ("fullprof", "instrument")])
def test_a_peak_equation_is_refused_and_named_under_strict_false(
        tmp_path, program, owner):
    """The equation moves a width or a position, and the file states neither
    the equation nor its effect: with it and without it the bytes are equal."""
    write = _EQUATION_WRITERS[program]
    st, inst = _with_equation(owner)
    path = "phases.0" if owner == "phase" else "instrument"
    with pytest.raises(ValueError, match="peak equation on the .* a different pattern"):
        write(st, inst, tmp_path / "a", diagnostics=[])
    assert not (tmp_path / "a").exists()
    d = []
    with collecting() as losses:
        write(st, inst, tmp_path / "a", diagnostics=d, strict=False)
    assert [x.where for x in _changed(d)] == [[f"{path}.peak_equations.0"]]
    assert "Peak equation" in [loss.setting for loss in losses]
    d = []
    write(*_with_equation(None), tmp_path / "b", diagnostics=d, strict=False)
    assert _changed(d) == []
    a, b = ((tmp_path / n).read_text(encoding="utf-8") for n in "ab")
    assert a.replace("a.xye", "b.xye") == b


@pytest.mark.parametrize("write, code", [
    (lambda st, i, p, d: write_topas_inp(st, p, diagnostics=d),
     "TOPAS_FIELD_NOT_WRITTEN"),
    (lambda st, i, p, d: rx.write_gsas_exp(st, p, diagnostics=d), CODE_NOT_WRITTEN),
    (lambda st, i, p, d: rx.write_gsas2_phase_cif(st, p, diagnostics=d),
     "GSAS2_CIF_FIELD_NOT_WRITTEN"),
    (lambda st, i, p, d: write_gsas_prm(i, p, diagnostics=d),
     "GSAS_PRM_FIELD_NOT_WRITTEN"),
    (lambda st, i, p, d: rx.write_gsas2_instprm(i, p, diagnostics=d),
     "GSAS2_INSTPRM_FIELD_NOT_WRITTEN"),
], ids=["str", "exp", "cif", "prm", "instprm"])
def test_the_other_writers_name_a_peak_equation_under_their_own_code(
        tmp_path, write, code):
    owner = "instrument" if "INSTPRM" in code or "PRM" in code else "phase"
    said = {}
    for which in (owner, None):
        d = []
        write(*_with_equation(which), tmp_path / f"{which}", d)
        said[which] = any("peak equation" in n.message for n in d if n.code == code)
    assert said == {owner: True, None: False}
    assert (tmp_path / owner).read_bytes() == (tmp_path / "None").read_bytes()


def _constrained(kind):
    st = _cubic("Mn", "O")
    if kind == "restraint":
        st.phases[0].restraints = [rx.BondRestraint(
            atom_i="A0", atom_j="A1", target=2.0, sigma=0.01)]
    elif kind == "across phases":
        st.phases.append(_cubic("Fe").phases[0].model_copy(update={"name": "two"}))
        st.restraints = [rx.LinearRestraint(
            terms=[("phases.0.cell.a", 1.0), ("phases.1.cell.a", -1.0)],
            target=0.0, sigma=0.01)]
    elif kind == "rigid body":
        from tests.test_rigid_body import Q_TRUE, body_structure
        st = body_structure(Q_TRUE)
    return st


_WHERE = {"restraint": "phases.0.restraints", "across phases": "restraints",
          "rigid body": "phases.0.rigid_bodies.0"}


@pytest.mark.parametrize("strict", [True, False])
@pytest.mark.parametrize("program", ["topas", "topas str", "fullprof", "gsas"])
@pytest.mark.parametrize("kind", sorted(_WHERE))
def test_a_restraint_and_a_rigid_body_are_named_and_never_refused(
        tmp_path, kind, program, strict):
    def note(structure):
        d = []
        target = tmp_path / "a"
        if program == "topas":
            write_topas_inp(structure, target, instrument=_xray(1.54),
                            pattern=_pattern(), diagnostics=d, strict=strict)
        elif program == "topas str":
            write_topas_inp(structure, target, diagnostics=d, strict=strict)
        elif program == "fullprof":
            write_fullprof_pcr(structure, target, instrument=_xray(1.54),
                               diagnostics=d, strict=strict)
        else:
            rx.write_gsas_exp(structure, target, diagnostics=d)
        return [n for n in d if "The calculated pattern does not depend" in n.message]

    (named,) = note(_constrained(kind))
    assert named.where == [_WHERE[kind]] and named.level == "warning"
    assert ("Define the rigid body in" if kind == "rigid body"
            else "Set the restraints in") in named.suggestion
    assert note(_constrained(None)) == []


@pytest.mark.parametrize("kind", [*sorted(_WHERE), None])
def test_the_gsas2_cif_names_a_restraint_and_a_rigid_body(tmp_path, kind):
    d = []
    rx.write_gsas2_phase_cif(_constrained(kind), tmp_path / "a.cif", diagnostics=d)
    said = [n.message for n in d if n.code == "GSAS2_CIF_FIELD_NOT_WRITTEN"]
    word = {None: None, "rigid body": "rigid bodies"}.get(kind, "restraints")
    assert (said == []) if word is None else (word in said[0])


def test_fullprof_names_the_flags_it_holds():
    """A `.pcr` written here gives codewords to the structure alone, so a freed
    width or instrument term is held in FullProf."""
    def notes(*paths):
        st, inst = _cubic("Mn"), _xray(1.54)
        for path in paths:
            owner = inst if path.startswith("instrument.") else st.phases[0]
            for name in path.split(".")[1:-1]:
                owner = getattr(owner, name)
            getattr(owner, path.split(".")[-1]).vary = True
        d = []
        text = from_structure(st, instrument=inst, diagnostics=d)
        return text, [n for n in _not_written(d) if "refine flag" in n.message]

    bare, none = notes()
    assert none == []
    text, (one,) = notes("phases.lor_size", "instrument.zero_shift")
    assert text == bare
    assert sorted(one.where) == ["instrument.zero_shift", "phases.0.lor_size"]
    assert "FullProf does not refine them" in one.message
    # a flag the file states is not in the note
    text, none = notes("phases.scale")
    assert text != bare and none == []


def test_fullprof_names_a_geometry_flag_beside_a_lost_absorption():
    """The absorption's note sits at ``instrument.geometry`` and says nothing
    of the other terms there, whose flags are held all the same."""
    inst = _xray(1.54)
    inst.geometry.thickness_mm = 0.5
    inst.geometry.sample_displacement.value = 0.05
    inst.geometry.sample_displacement.vary = True
    d = []
    from_structure(_cubic("Mn"), instrument=inst, diagnostics=d, strict=False)
    assert ["instrument.geometry"] in [n.where for n in _changed(d)]
    (note,) = [n for n in _not_written(d) if "refine flag" in n.message]
    assert note.where == ["instrument.geometry.sample_displacement"]


def test_fullprof_names_an_occupancy_flag_on_a_restated_phase():
    """The restatement's note covers the cell and the coordinates. A free
    occupancy is held there as on any phase, and a free Biso has a codeword."""
    atom = rx.Atom(label="Al", species="Al", x=_p(0.352), y=_p(0.352),
                   z=_p(0.352), occ=_p(1.0), biso=_p(0.3))
    st = rx.Structure(phases=[rx.Phase(
        name="r", space_group="R -3 c:R", atoms=[atom],
        cell=rx.Cell(a=_p(5.13), b=_p(5.13), c=_p(5.13),
                     alpha=_p(55.3), beta=_p(55.3), gamma=_p(55.3)))])
    phase = st.phases[0]
    for p in (phase.cell.a, *(getattr(phase.atoms[0], n)
                              for n in ("x", "occ", "biso"))):
        p.vary = True
    d = []
    from_structure(st, instrument=_xray(1.54), diagnostics=d)
    assert "FULLPROF_RHOMBOHEDRAL_RESTATED" in [n.code for n in d]
    (note,) = [n for n in _not_written(d) if "refine flag" in n.message]
    assert note.where == ["phases.0.atoms.Al.occ"]


def _flag_note(diagnostics):
    return [n.where for n in diagnostics if "refine flag" in n.message]


def test_fullprof_says_an_anisotropic_sites_b_is_held():
    """The file holds B and no tensor, so the tensor's flags have no value
    there to be held at; the site's own note says B is held."""
    st = _cubic("Mn")
    st.phases[0].atoms[0].aniso = rx.AnisoU(**{
        k: rx.Parameter(value=v, vary=True) for k, v in dict(
            u11=0.01, u22=0.01, u33=0.01, u12=0.0, u13=0.0, u23=0.0).items()})
    d = []
    from_structure(st, instrument=_xray(1.54), diagnostics=d, strict=False)
    assert _flag_note(d) == []
    (note,) = _changed(d)
    assert "FullProf holds it" in note.message


def test_fullprof_names_an_emission_lines_flag_only_where_line_8_has_it():
    harmonic = _harmonic()
    harmonic.source.harmonics[0].weight.vary = True
    d = []
    from_structure(_cubic("Mn"), instrument=harmonic, diagnostics=d, strict=False)
    assert _flag_note(d) == []
    three = _xray(1.54)
    line = three.source.lines[0]
    three.source.lines = [line] + [line.model_copy(deep=True, update={
        "weight": rx.Parameter(value=0.5, vary=True)}) for _ in range(2)]
    d = []
    from_structure(_cubic("Mn"), instrument=three, diagnostics=d, strict=False)
    assert ["instrument.source.lines"] in [n.where for n in _changed(d)]
    assert _flag_note(d) == [["instrument.source.lines.1.weight"]]


def test_topas_names_a_term_tied_to_a_flag_it_cannot_write(tmp_path):
    """Both phases' extinctions refine as one in rietx, and a file without
    ``instrument=`` states neither."""
    st = _cubic("Mn", extinction=_p(5.0, min=0.0))
    st.phases.append(st.phases[0].model_copy(deep=True, update={"name": "two"}))
    ref = rx.Refinement(st, _xray(1.54))
    ref.set_vary("phases.*.extinction", True)
    ref.tie_equal("phases.*.extinction")
    d = []
    write_topas_inp(ref.structure, tmp_path / "a.inp", free=ref, diagnostics=d)
    (note,) = [n for n in d if n.where]
    assert note.where == ["phases.0.extinction", "phases.1.extinction"]


def test_topas_names_the_held_background_terms_it_refines(tmp_path):
    """TOPAS's ``bkg`` takes one flag, so one free coefficient frees them all."""
    inst = _xray(1.54)
    terms = inst.background.coefficients
    terms[0].vary = True
    held = [f"instrument.background.c{k}" for k in range(1, len(terms))]
    write = partial(write_topas_inp, _cubic("Mn"), tmp_path / "a.inp",
                    instrument=inst, pattern=_pattern())
    d = []
    write(diagnostics=d)
    assert "bkg @" in (tmp_path / "a.inp").read_text(encoding="utf-8")
    assert _flag_note(d) == [held]
    for c in terms:
        c.vary = True
    d = []
    write(diagnostics=d)
    assert _flag_note(d) == []


def _free_everything(st, inst):
    phase = st.phases[0]
    for p in (phase.cell.a, phase.scale, phase.lor_size, phase.atoms[0].biso,
              phase.atoms[0].occ, inst.zero_shift, inst.profile.u, inst.profile.x,
              inst.geometry.sample_displacement, inst.geometry.axial_sl,
              *inst.background.coefficients):
        p.vary = True
    return st, inst


@pytest.mark.parametrize("whole", [False, True])
def test_a_topas_input_written_from_the_stored_flags_frees_what_they_free(
        tmp_path, whole):
    """Read back by rietx's own reader: the structure's free set through
    ``TopasConstraints``, the rest as the file's free ``prm`` names."""
    import re

    from rietx.io.projects.topas_refined import stored_rows
    from rietx.io.projects.topas_ties import TopasConstraints

    st, inst = _free_everything(_cubic("Mn"), _xray(1.54))
    d = []
    write_topas_inp(st, tmp_path / "a.inp", instrument=inst, diagnostics=d,
                    pattern=_pattern() if whole else None)
    assert not [n for n in d if "refine flag" in n.message]
    read = TopasConstraints()
    rx.read_project_model(tmp_path / "a.inp").to_structure(constraints=read)
    stored = {r.path for r in stored_rows(st) if r.vary}
    # lor_size is an equation in TOPAS, which the reader names and does not take
    assert {p for p, free in read.free.items() if free} == stored - {"phases.0.lor_size"}
    text = (tmp_path / "a.inp").read_text(encoding="utf-8")
    free = {"p0_lor_size", "prof_u", "prof_x"}
    if whole:
        free |= {"geom_sample_displacement", "geom_axial_sl"}
        assert "bkg @" in text and "th2_offset zero_shift 0" in text
    assert set(re.findall(r"^prm (\w+) [-\d]", text, re.M)) == free


def test_a_topas_input_names_a_flag_it_cannot_write(tmp_path):
    """TOPAS could refine a wavelength; this writer states it as a number. A
    free March r at 1 is written, since the fit moves it."""
    st, inst = _cubic("Mn", preferred_orientation=rx.PreferredOrientation(
        axis=(0, 0, 1))), _xray(1.54)
    st.phases[0].preferred_orientation.r.vary = True
    inst.source.lines[0].wavelength.vary = True
    d = []
    write_topas_inp(st, tmp_path / "a.inp", instrument=inst, pattern=_pattern(),
                    diagnostics=d)
    (note,) = [n for n in d if "refine flag" in n.message]
    assert note.code == "TOPAS_FIELD_NOT_WRITTEN"
    assert note.where == ["instrument.source.lines.0.wavelength"]
    assert "prm p0_preferred_orientation_r 1.0 min 1e-06\n" in (
        tmp_path / "a.inp").read_text(encoding="utf-8")


def test_a_bare_p1_list_names_the_flags_it_holds(tmp_path):
    """``p1_expand=True`` alone writes every copy held; with ``scale=`` beside
    it the copies refine as the model does, and nothing is held."""
    from tests.test_projects_topas import _magnetic_phase

    st = rx.Structure(phases=[_magnetic_phase("oblique", vary=True)])
    st.phases[0].cell.a.vary = True

    def note(**kw):
        d = []
        write_topas_inp(st, tmp_path / "a.inp", p1_expand=True, diagnostics=d, **kw)
        return [n for n in d if "refine flag" in n.message]

    (held,) = note()
    assert held.code == "TOPAS_FIELD_NOT_WRITTEN"
    assert "@" not in (tmp_path / "a.inp").read_text(encoding="utf-8")
    assert {"phases.0.cell.a", "phases.0.atoms.Fe1.moment.dof0"} <= set(held.where)
    assert note(scale="rietx") == []


def _harmonic():
    inst = rx.Instrument.constant_wavelength_neutron(1.54)
    inst.source.harmonics = [rx.Harmonic(order=2, weight=_p(0.01))]
    return inst


def _edit(change):
    inst = _xray(1.54)
    change(inst)
    return inst


@pytest.mark.parametrize("make, path", [
    (lambda: _edit(lambda i: setattr(i.zero_shift, "value", 0.02)),
     "instrument.zero_shift"),
    (lambda: _edit(lambda i: setattr(i.geometry.sample_displacement, "value", 0.02)),
     "instrument.geometry.sample_displacement"),
    (lambda: _edit(lambda i: setattr(i.geometry.sample_transparency, "value", 0.002)),
     "instrument.geometry.sample_transparency"),
    (lambda: _edit(lambda i: setattr(i.geometry.axial_sl, "value", 0.02)),
     "instrument.geometry.axial_sl"),
    (lambda: _edit(lambda i: setattr(i.geometry, "divergence_slit", "automatic")),
     "instrument.geometry.divergence_slit"),
    (lambda: _edit(_overspill),
     "instrument.geometry.specimen_length_mm"),
    (lambda: _edit(lambda i: setattr(i.geometry, "mu_t", 0.4)),
     "instrument.geometry.mu_t"),
    (lambda: _edit(lambda i: setattr(i.geometry, "thickness_mm", 0.1)),
     "instrument.geometry.thickness_mm"),
    (lambda: _edit(lambda i: setattr(i.geometry, "kind", "flat_plate_transmission")),
     "instrument.geometry.kind"),
    (lambda: _edit(lambda i: setattr(i, "extra_components", [rx.HumpComponent(
        position=_p(30.0), height=_p(5.0), fwhm=_p(4.0))])),
     "instrument.extra_components"),
    (lambda: _edit(lambda i: setattr(i, "peak_equations", _peak_equations(
        "shift", "y*tan(theta)", y=0.1))), "instrument.peak_equations.0"),
    (_harmonic, "instrument.source.harmonics"),
])
def test_topas_without_a_pattern_names_each_instrument_term_it_leaves_out(
        tmp_path, make, path):
    """``instrument=`` alone gives the ``str`` blocks their peak shape, for a
    pattern already in TOPAS, so nothing is refused (the settled answer)."""
    d = []
    with collecting() as losses:
        write_topas_inp(_cubic("Mn"), tmp_path / "a.inp", instrument=make(),
                        diagnostics=d)
    (note,) = [n for n in d if n.code == "TOPAS_FIELD_NOT_WRITTEN"]
    assert note.where == [path]
    assert len(losses) == 1
    assert "not in this file: the data, wavelengths" in (
        tmp_path / "a.inp").read_text(encoding="utf-8")


def test_topas_without_a_pattern_names_nothing_at_the_off_states(tmp_path):
    """The header line still says what the file does not hold. A capillary with
    µR = 0 has the correction off, so it loses nothing."""
    capillary = _xray(1.54)
    capillary.geometry.kind, capillary.geometry.mu_r = "debye_scherrer", 0.0
    for inst in (_xray(1.54), capillary):
        d = []
        write_topas_inp(_cubic("Mn"), tmp_path / "a.inp", instrument=inst, diagnostics=d)
        assert d == []
    header = "not in this file: the data"
    assert header in (tmp_path / "a.inp").read_text(encoding="utf-8")
    for kw in ({}, {"instrument": _xray(1.54), "pattern": _pattern()}):
        write_topas_inp(_cubic("Mn"), tmp_path / "b.inp", **kw)
        assert header not in (tmp_path / "b.inp").read_text(encoding="utf-8")


# --- f′ and f″ a caller chose (WP-1911) --------------------------------------

def _dispersion_rows(text):
    import re
    found = re.search(r"load f0_f1_f11_atom f1 f11 \{\n(.*?)\n  \}", text, re.S)
    return {} if found is None else {
        sp: (float(a), float(b)) for sp, a, b in map(str.split, found[1].splitlines())}


@pytest.mark.parametrize("pattern", [True, False])
def test_a_topas_input_states_the_dispersion_a_caller_chose(tmp_path, pattern):
    """The keyword and its example are the Technical Reference's (version 5,
    § 9.6, p. 92). The pairs are the ones rietx's own fit uses."""
    from rietx.crystallography.dispersion import resolve

    def rows(dispersion):
        inst = _xray(1.54)
        inst.source.dispersion = dispersion
        write_topas_inp(_cubic("Mn", "O"), tmp_path / "a.inp", instrument=inst,
                        pattern=_pattern() if pattern else None)
        return _dispersion_rows((tmp_path / "a.inp").read_text(encoding="utf-8"))

    chosen = rx.Dispersion(overrides={"Mn": (-1.25, 2.5)})
    used = resolve(["Mn"], 1.54, chosen.overrides)
    assert rows(chosen) == {"Mn": (used["Mn"].real, used["Mn"].imag)}
    assert rows(None) == {"Mn": (0.0, 0.0), "O": (0.0, 0.0)}
    # a table's values against a table's: TOPAS looks its own up, as before
    assert rows(rx.Dispersion()) == {}
    assert rows(rx.Dispersion(overrides={"Zn": (-3.1, 0.5)})) == {}


def test_a_neutron_file_states_no_dispersion(tmp_path):
    inst = rx.Instrument.constant_wavelength_neutron(1.54)
    write_topas_inp(_cubic("Mn"), tmp_path / "a.inp", instrument=inst,
                    pattern=_pattern())
    assert "f0_f1_f11_atom" not in (tmp_path / "a.inp").read_text(encoding="utf-8")


@pytest.mark.parametrize("dispersion, words", [
    (None, "anomalous dispersion is off"),
    (rx.Dispersion(overrides={"Mn": (-1.0, 2.0)}), "f″ given for Mn")])
def test_a_gsas_instrument_file_names_the_dispersion_it_cannot_state(
        tmp_path, dispersion, words):
    from rietx.io.instrument_profile import write_gsas_prm

    inst = _xray(1.54)
    inst.source.dispersion = dispersion
    for write in (write_gsas_prm, rx.write_gsas2_instprm):
        with collecting() as losses:
            write(inst, tmp_path / "a", diagnostics=(d := []))
        assert any(words in n.message for n in d)
        assert "Anomalous dispersion" in [loss.setting for loss in losses]
