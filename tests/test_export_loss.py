"""A writer's ``strict=False``, and the mappings that made refusals exact (WP-2378).

The maintainer's ruling of 2026-12-17: an export for another program writes
the file "just without those settings (closest equivalent offered)", after
saying which. ``strict=True`` stays the default for a Python caller.
"""

import math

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
     "phases.0.atoms.0.occ", "info"),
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
    assert [x.where for x in _changed(d)] == [["phases.0.atoms.0.aniso"]]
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
    assert ["phases.0.atoms.0.aniso"] in [x.where for x in _changed(d)]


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
        setting_changed(False, notes, "refused", where="phases.0.atoms.0.occ",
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
    lambda g: setattr(g, "kind", "flat_plate_transmission"),
], ids=["thickness", "transmission"])
def test_topas_names_the_absorption_rietx_infers_under_strict_false(tmp_path, change):
    """An absorption rietx applies with no µR or µt stated has no TOPAS
    statement; the GUI's export names it, so its list cannot say every setting
    was exported (WP-2378's review). The default writes it as before, the
    writers' default being an open question on the PR."""
    inst = _xray(1.54)
    change(inst.geometry)
    write_topas_inp(_cubic("Mn"), tmp_path / "a.inp", instrument=inst,
                    pattern=_pattern(), diagnostics=[])
    d = []
    write_topas_inp(_cubic("Mn"), tmp_path / "b.inp", instrument=inst,
                    pattern=_pattern(), diagnostics=d, strict=False)
    assert [x.message for x in _changed(d)] == [
        "Absorption correction. The file states none."]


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
    neither has the background nor refines one. The bytes are what they were."""
    inst = _xray(1.54)
    inst.background = _backgrounds()[kind]
    d = []
    text = from_structure(_cubic("Mn"), instrument=inst, diagnostics=d, strict=strict)
    (note,) = _not_written(d)
    assert note.level == "warning"
    assert note.where == ["instrument.background"]
    assert "does not state the background" in note.message
    assert "flat background of height 10" in note.message
    assert "held" in note.message and "FullProf" in note.suggestion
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
    ({"lor_size": 0.1}, "sample broadening", ["lor_size"], "Sample broadening"),
    ({"lor_strain": 0.1}, "sample broadening", ["lor_strain"], "Sample broadening"),
    ({"gauss_size": 0.01}, "sample broadening", ["gauss_size"], "Sample broadening"),
    ({"gauss_strain": 0.01}, "sample broadening", ["gauss_strain"],
     "Sample broadening"),
    # the block replaces lor_strain, whose stored value rietx ignores
    ({"microstrain": _stephens(s400=1.0, s040=1.0, s004=1.0), "lor_strain": 0.1},
     "sample broadening",
     ["microstrain.s400", "microstrain.s040", "microstrain.s004"],
     "Sample broadening"),
    ({"preferred_orientation": rx.PreferredOrientation(
        axis=(0, 0, 1), r=rx.Parameter(value=0.8))},
     "preferred orientation", ["preferred_orientation.r"], "Preferred orientation"),
    ({"texture": rx.SphericalHarmonicTexture(order=4, coefficients={
        "c4_1": rx.Parameter(value=0.3)})},
     "texture", ["texture.c4_1"], "Spherical-harmonics texture"),
    ({"extinction": 0.5}, "extinction", ["extinction"], "Extinction"),
])
def test_gsas_names_each_histogram_term_it_drops(tmp_path, fields, words, where,
                                                 dialog):
    """GSAS keeps these with a histogram and the file has none, so nothing
    stands in their place. The file is the one a phase without them writes."""
    fields = {k: rx.Parameter(value=v) if isinstance(v, float) else v
              for k, v in fields.items()}
    d = []
    with collecting() as losses:
        rx.write_gsas_exp(_cubic("Mn", **fields), tmp_path / "a.EXP", diagnostics=d)
    (note,) = _not_written(d)
    assert note.level == "warning"
    assert sorted(note.where) == sorted(f"phases.0.{w}" for w in where)
    assert note.message.startswith(f"The .EXP does not state the {words} of 'syn'. ")
    assert "nothing stands in" in note.message and "GSAS" in note.suggestion
    assert dialog in [loss.setting for loss in losses]
    rx.write_gsas_exp(_cubic("Mn"), tmp_path / "b.EXP")
    assert (tmp_path / "a.EXP").read_bytes() == (tmp_path / "b.EXP").read_bytes()


def test_gsas_names_every_term_of_every_phase_in_one_note(tmp_path):
    first, second = _cubic("Mn", extinction=rx.Parameter(value=0.5)), _cubic("Fe")
    first.phases[0].lor_size.value = 0.1
    second.phases[0].name = "other"
    second.phases[0].gauss_size.value = 0.01
    d = []
    rx.write_gsas_exp(rx.Structure(phases=first.phases + second.phases),
                      tmp_path / "a.EXP", diagnostics=d)
    (note,) = _not_written(d)
    assert note.where == ["phases.0.lor_size", "phases.0.extinction",
                          "phases.1.gauss_size"]
    assert ("the sample broadening and extinction of 'syn'; the sample broadening "
            "of 'other'" in note.message)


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
