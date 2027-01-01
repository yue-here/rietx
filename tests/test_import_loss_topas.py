"""What the TOPAS reader does with everything a ``.inp`` states (WP-1911).

``test_import_loss.py`` asks this of the other readers.  Two checks here:

* **The keywords.**  Every keyword has one row in :mod:`.coverage`, inside a
  phase and outside one, and a word no row holds is named at read.
* **The fields.**  Each field of the parsed model has a row below, measured by
  planting another value.
"""

from __future__ import annotations

import ast
import dataclasses
import re
from pathlib import Path

import pytest

import rietx as rx
from rietx.io.projects import coverage, topas, topas_left_out, topas_tof
from rietx.io.projects.coverage import Stance
from rietx.io.projects.import_loss import CODE_SETTING
from rietx.io.projects.topas import read_topas_inp, to_instrument, to_structure
from rietx.io.projects.topas_ties import TopasConstraints
from tests.test_import_loss import (
    _FIGURE,
    _check,
    _classes,
    _dumped,
    _first_paths,
    _measure,
    _other,
    _outcome,
)
from tests.test_projects_topas_tof import _HEAD, _PHASE, _SHAPE

HERE = Path(__file__).parent
FILES = sorted((HERE / "data").rglob("*.inp"))
TESTS = sorted([*HERE.glob("test_projects_topas*.py"), *HERE.glob("test_topas_*.py"),
                HERE / "topas_export_cases.py"])

_CELL = "a 5.0 b 6.0 c 7.0 al 90 be 90 ga 90\n"
_SITE = "site A1 x 0 y 0 z 0 occ Ca+2 1 beq 0.5\n"
_STR = f'str\nphase_name "P"\nspace_group "P 1"\n{_CELL}scale @ 0.001\n{_SITE}'


@pytest.fixture
def read(tmp_path):
    """``text -> (the model, the read's notes, the build's notes)``."""
    def read(text, **kw):
        path = tmp_path / "one.inp"
        path.write_text(text, encoding="utf-8")
        at_read, at_build = [], []
        model = read_topas_inp(path, diagnostics=at_read)
        to_structure(model, diagnostics=at_build, **kw)
        return model, at_read, at_build
    return read


def _said(notes, code):
    return " ".join(d.message for d in notes if d.code == code)


# --- the keywords -------------------------------------------------------------


def test_every_keyword_outside_a_phase_has_one_row():
    rows = [kw for f in coverage.FILE_FEATURES for kw in f.keywords]
    assert len(rows) == len(set(rows))
    assert not coverage.PHASE_SCOPE.intersection(rows)
    for feat in coverage.FILE_FEATURES:
        assert (feat.changes_numbers is not None) == (feat.stance is Stance.REPORTED)
        assert feat.why or feat.stance in (Stance.READ, Stance.IGNORED), feat.name


@pytest.mark.parametrize("path", FILES, ids=lambda p: p.name)
def test_every_word_of_a_repository_file_is_sorted(path):
    model = read_topas_inp(path)
    assert model.coverage._unread_words == () == model.coverage.unread_calls


def _strings(path):
    """Every string a test module writes, an f-string's values as 0."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    inner = {id(v) for n in ast.walk(tree) if isinstance(n, ast.JoinedStr)
             for v in n.values}
    inner |= {id(n.body[0].value) for n in ast.walk(tree)
              if isinstance(n, (ast.Module, ast.FunctionDef, ast.ClassDef))
              and isinstance(n.body[0], ast.Expr)}
    for n in ast.walk(tree):
        if id(n) in inner:
            continue
        if isinstance(n, ast.JoinedStr):
            yield "".join(v.value if isinstance(v, ast.Constant) else " 0 "
                          for v in n.values)
        elif isinstance(n, ast.Constant) and isinstance(n.value, str):
            yield n.value


#: What opens a line in those texts and is not a keyword: macro definitions,
#: names a definition or a declaration gives, a species, a group, an exponent
#: cut from its number, and prose.
_NOT_KEYWORDS = {"macro", "if", "keep", "keep2", "keepme", "drop", "drop2", "k",
                 "apa", "tite", "tof_axis", "Ni", "Cc", "e1",
                 "Next", "and", "Edit", "XY", "Cal",
                 "Init", "LO", "Mon", "Q", "R", "Save"}


def test_every_keyword_the_tests_write_is_sorted():
    words = {w for path in TESTS for text in _strings(path) if "\n" in text
             for w in topas_left_out._OPENING_WORD.findall(
                 topas_left_out.bare(topas.strip_comments(text)))}
    assert len(words) > 60
    assert {w for w in words if not coverage.sorted_word(w)} <= _NOT_KEYWORDS


@pytest.mark.parametrize("text", [
    f'xdd "a.xy"\nnew_keyword 1\n{_STR}', f"{_STR}new_keyword 1\n",
    f"iters 3;new_keyword 1\n{_STR}"])
def test_a_word_nobody_sorted_is_named(read, text):
    model, _, built = read(text)
    assert model.coverage._unread_words == ("new_keyword",)
    assert "new_keyword, which this reader has no row for" in _said(built, CODE_SETTING)


@pytest.mark.parametrize(("second", "named"), [
    ("beq bb 0.5", True), ("beq = bb + 0.2; : 0.7", True),
    ("beq bb 0.9", True),                          # one name at two values
    ("beq cc 0.5", False), ("beq 0.5", False)])
def test_a_constraint_nobody_asked_for_is_named(read, second, named):
    """The values are read and the tie between them is not, which
    ``constraints=`` is for: a caller who passes one is told nothing twice."""
    text = _STR.replace("beq 0.5", "beq bb 0.5") + f"site A2 x 0.5 y 0 z 0 occ O 1 {second}\n"
    _, _, built = read(text)
    assert ("1 constraint(s)" in _said(built, CODE_SETTING)) == named
    if second != "beq bb 0.9":                     # refused where they are asked for
        _, _, built = read(text, constraints=TopasConstraints())
        assert not _said(built, CODE_SETTING)


def test_a_phase_keyword_outside_a_phase_is_named_and_builds(read):
    """A refused construct is legal inside a phase alone, and the file read
    before this keyword was looked for there."""
    _, _, built = read(f'xdd "a.xy"\nocc_merge\n{_STR}')
    assert "occ_merge, which this reader has no row for" in _said(built, CODE_SETTING)


@pytest.mark.parametrize("text", [
    f'prm new_name 1\nnew_name\n{_STR}',                       # a declared name
    f"macro New_Name {{ iters 1 }}\nNew_Name\n{_STR}",         # the file's macro
    f'xdd "new_keyword.xy"\n{_STR}',
    f"prm a1 = 1\n  + 2;\n{_STR}", f"gui_new_word 1\n{_STR}"])
def test_what_is_no_keyword_is_not_named(read, text):
    assert read(text)[0].coverage._unread_words == ()


# --- outside a phase ----------------------------------------------------------


@pytest.mark.parametrize("line, row", [
    ("scale_pks = Sin(Th);", "phase scaling"),
    ("only_penalties", "restraints and penalties"),
    ("prm k 1 penalty = (k - 1)^2;", "restraints and penalties"),
    ("capillary_diameter_mm 0.5", "specimen corrections"),
    ("normalize_FCs", "scattering factors"),
    ("pdf_data", "pair distribution function"),
    ("Absorption(@, 20)", "specimen corrections"),
])
@pytest.mark.parametrize("text", ["{0}\nxdd \"a.xy\"\n" + _STR,
                                  "xdd \"a.xy\"\n{0}\n" + _STR])
def test_a_term_of_the_pattern_is_a_warning_wherever_it_is_stated(read, text, line, row):
    """Before, a keyword outside a ``str`` was met by nothing."""
    model, notes, _ = read(text.format(line))
    assert row in _said(notes, "TOPAS_FEATURES_NOT_IMPORTED")
    [hit] = [h for h in model.coverage.reported if h.feature.name == row]
    assert hit.phases == ()


def test_a_penalty_on_a_declaration_inside_a_phase_is_a_warning(read):
    """The phase's own mask blanks a declaration to the end of its line."""
    _, notes, _ = read(f"{_STR}prm k 1 penalty = (k - 1)^2;\n")
    assert "penalty" in _said(notes, "TOPAS_FEATURES_NOT_IMPORTED")


@pytest.mark.parametrize("line, words", [
    ("exclude 20 30", "excluded regions (exclude 20 30)"),
    ("smooth 3", "a treatment of the measured points before the fit (smooth 3)"),
    ("rebin_with_dx_of 0.02", "a treatment of the measured points"),
    ("range 2", "which scan of the data file was fitted (range 2)"),
    ("weighting = 1 / Yobs;", "a weighting of the points (weighting = 1 / Yobs)"),
    ("fit_obj = 3 Gauss(20, 1);", "a function added to the calculated pattern"),
    ("PV(@, 10, @, 20, @, 1, @, 0.5)", "a peak of no phase (PV(@, 10"),
    ("weight_percent_amorphous 12", "an amorphous content"),
    ("use_tube_dispersion_coefficients", "anomalous terms from the laboratory-tube"),
    ("dont_merge_Friedel_pairs", "how the single-crystal reflections were merged"),
    ("lor_fwhm = 0.1 Abs(H);", "a peak width that depends on hkl"),
])
def test_an_unusual_setting_is_named(read, line, words):
    _, notes, built = read(f'xdd "a.xy"\n{line}\n{_STR}')
    assert words in _said(built, CODE_SETTING)
    assert not _said(notes, "TOPAS_FEATURES_NOT_IMPORTED")


@pytest.mark.parametrize("line, words", [
    ("ADPs_Keep_PD", "a limit keeping the displacement tensors"),
    ("lor_fwhm = 0.1 Abs(H) / Cos(Th);", "in phase 'P': a peak width that depends on hkl"),
    ("exclude 20 30", "excluded regions"),
    ("spiked_phase_measured_weight_percent 10", "an internal standard"),
])
def test_an_unusual_setting_after_a_phase_is_named(read, line, words):
    assert words in _said(read(f"{_STR}{line}\n")[2], CODE_SETTING)


#: What nearly every file states of its pattern, its instrument and its run.
_ORDINARY = '''r_wp 9.1 r_exp 4.2 gof 2.1
iters 100000
do_errors
prm sc 0.001
xdd "a.xye" xye_format
  x_calculation_step = Yobs_dx_at(Xo); convolution_step 2
  start_X 15 finish_X 120
  bkg @ 10 -2 0.3
  weighting = 1 / SigmaYobs^2;
  LP_Factor(0)
  CuKa5(0.0001)
  Rp 217.5 Rs 217.5
  Zero_Error(@, 0.01)
  Simple_Axial_Model(@, 8)
  One_on_X(@, 100)
  str
    phase_name "P" space_group "P 1"
    a @ 5.0 b @ 6.0 c @ 7.0 al 90 be 90 ga 90
    scale = sc; : 0.001
    CS_L(@, 200)
    Strain_G(@, 0.05)
    TCHZ_Peak_Type(@, 0, @, 0, @, 0.01, @, 0, @, 0.05, @, 0)
    site A1 num_posns 1 x @ 0.1 y 0 z 0 occ Ca+2 1 beq bA 0.5 min 0 max 3
    r_bragg 2.1
    phase_out a.txt load out_record { out_eqn = I; out_fmt "%g" }
'''


def test_an_ordinary_file_gets_no_note(read):
    """A note on every file teaches its reader to skip it.  The peak shape and
    the zero stay on ``coverage``, and the rest on the model or in the file."""
    model, notes, built = read(_ORDINARY)
    assert built == []
    assert [d.code for d in notes] == ["TOPAS_SPECIES_NORMALISED"]
    assert {h.feature.name for h in model.coverage.reported} == {
        "peak profile", "2θ corrections", "size and strain broadening",
        "site multiplicity", "background functions", "weighting"}


@pytest.mark.parametrize("path", FILES, ids=lambda p: p.name)
def test_a_repository_file_gets_no_setting_note(path):
    model = read_topas_inp(path)
    for dataset in {ph.dataset for ph in model.phases}:
        notes = []
        if dataset not in model.tof_banks:
            to_structure(model, dataset=dataset, aniso=True, diagnostics=notes)
        elif not model.tof_banks[dataset].refused:
            topas_tof.to_tof_refinement(model, dataset=dataset,
                                        two_theta_bank_deg=90.0, diagnostics=notes)
        assert _said(notes, CODE_SETTING) == ""


def test_a_dataset_answers_for_its_own_statements(read):
    text = (f'xdd "a.xy"\nexclude 20 30\n{_STR}'
            + f'xdd "b.xy"\nexclude 40 50\n{_STR.replace(chr(34) + "P" + chr(34), "Q")}')
    said = _said(read(text, dataset=1)[2], CODE_SETTING)
    assert "in dataset 1: excluded regions (exclude 40 50)" in said
    assert "20 30" not in said


def test_a_time_of_flight_build_names_an_excluded_region(tmp_path):
    path = tmp_path / "t.inp"
    path.write_text(_HEAD + "  exclude 9000 9500\n" + _PHASE + _SHAPE,
                    encoding="utf-8")
    notes = []
    topas_tof.to_tof_refinement(read_topas_inp(path), dataset=0,
                                two_theta_bank_deg=90.0, diagnostics=notes)
    assert "excluded regions (exclude 9000 9500)" in _said(notes, CODE_SETTING)


# --- blocks that are not a ``str`` ---------------------------------------------


@pytest.mark.parametrize("keyword, words", topas_left_out.BLOCKS.items())
def test_a_phase_no_structure_is_built_from_is_named(read, keyword, words):
    """Before, a build of the other phases said nothing of it."""
    _, _, built = read(f'{_STR}{keyword}\nphase_name "H"\nspace_group "P 1"\na 3\n')
    assert (f"{words} (`{keyword}` 'H'), which is not built"
            in _said(built, CODE_SETTING))


def test_a_dummy_str_keeps_its_sites(read):
    """Before, its sites joined the phase above: it is a sibling of ``str`` in
    the § 5.1 tree, and the chunk of a ``str`` ran on through it."""
    model, _, _ = read(f'{_STR}dummy_str\nphase_name "D"\nspace_group "P 1"\n'
                       f'a 9 b 9 c 9\nsite B1 x 0.5 y 0 z 0 occ O 1 beq 0.5\n')
    [phase] = model.phases
    assert [s.label for s in phase.sites] == ["A1"] and phase.cell["a"] == 5.0


# --- the file's own macros ----------------------------------------------------


@pytest.mark.parametrize("body, words", [
    ("scale_pks = 3;", "phase scaling"),
    ("PO(0.5, 1,, 1 1 1)", "preferred orientation"),
    ("Inner", "phase scaling"),
    ("scale 2", "macro of the file's own"),        # beside the block's own scale
    ("rigid point_for_site A1 ux 0", "macro of the file's own"),
])
def test_what_a_macro_of_the_file_states_is_named(read, body, words):
    """Before, a call to one was known and its body met by nothing."""
    _, notes, _ = read(f"macro Inner {{ scale_pks = 2; }}\nmacro Mine {{ {body} }}\n"
                       f"{_STR}Mine\n")
    assert re.search(words, _said(notes, "TOPAS_FEATURES_NOT_IMPORTED"))


def test_a_site_in_a_macro_of_the_file_is_refused(read):
    """Nothing else states it, so the model would be a site short."""
    with pytest.raises(topas.TopasInpError, match="macro the file defines, which states"):
        read(f"macro Mine {{ site B1 x 0.5 y 0 z 0 occ O 1 beq 1 }}\n{_STR}Mine\n")


@pytest.mark.parametrize("text", [
    f"macro Mine {{ scale_pks = 2; }}\n{_STR}",                 # defined, not called
    f"macro Mine(site) {{ out_eqn = site; }}\n{_STR}Mine(3)\n"])
def test_a_macro_that_states_nothing_of_the_model_is_not_named(read, text):
    assert not _said(read(text)[1], "TOPAS_FEATURES_NOT_IMPORTED")


@pytest.mark.parametrize("text, terms, refined", [
    ("bkg @ 1 2 3", 3, True), ("bkg ! 1 2 3", 3, False), ("bkg 1 2", 2, False),
    ("bkg bk 1` 2`_0.1 3", 3, True), ("bkg !bk 1 2 3", 3, False)])
def test_a_named_background_list_is_read(read, text, terms, refined):
    """Before, a list with a name read as no list (srm1976a's own)."""
    model, _, _ = read(f"{text}\n{_STR}")
    assert (model.background_terms, model.background_refined) == (terms, refined)


# --- the polarisation ---------------------------------------------------------

_CU = "la 1 lo 1.5406 lh 0.5\n"


@pytest.mark.parametrize("card, k", [
    ("LP_Factor(90)", 1.0), ("LP_Factor( 26.6 )", 0.556), ("LP_Factor(17)", 0.522),
    ("LP_Factor(!mono, 90)", 1.0), ("LP_Factor(@, 26.4`_0.2)", 0.555),
    ("prm !mono 90\nLP_Factor(mono)", 1.0),
    ("LP_Factor(0)", None), ("", None), ("neutron_data\nLP_Factor(90)", None)])
@pytest.mark.parametrize("beam", [_CU, "CuKa5(0.0001)\n"])
def test_a_polarisation_no_preset_sets_is_named(read, card, k, beam):
    """Before, no form was named, and the two-argument one was not read."""
    _, _, built = read(f'xdd "a.xy"\n{beam}{card}\n{_STR}')
    said = [d for d in built if d.where == ["instrument.polarization"]]
    assert len(said) == (k is not None)
    if k is not None:
        assert said[0].value == pytest.approx(k, abs=5e-4)
        assert f"K = {k:.4g}"[:8] in said[0].message


def test_an_angle_that_is_no_number_is_named_with_no_value(read):
    model, _, built = read(f'xdd "a.xy"\n{_CU}LP_Factor(unset_name)\n{_STR}')
    [note] = [d for d in built if d.where == ["instrument.polarization"]]
    assert note.value is None and "LP_Factor(unset_name)" in note.message
    with pytest.raises(topas.TopasInpError, match="give no one angle"):
        to_structure(model, scale="rietx")


def test_each_dataset_reads_its_own_polarisation(tmp_path):
    """The first dataset's angle was used for every one's scale."""
    second = _STR.replace('"P"', '"Q"')
    path = tmp_path / "two.inp"
    path.write_text(f'xdd "a.xy"\nLP_Factor(0)\n{_STR}xdd "b.xy"\nLP_Factor(90)\n'
                    f"{second}", encoding="utf-8")
    model = read_topas_inp(path)
    for dataset, k in ((0, 0.5), (1, 1.0)):
        file, ours = (to_structure(model, dataset=dataset, scale=scale).phases[0].scale.value
                      for scale in ("file", "rietx"))
        assert ours == pytest.approx(file / k)


# --- the fields ---------------------------------------------------------------

_MODEL = '''r_wp 9.1 gof 2.1
prm sc 0.001
xdd "a.xy"
  start_X 15 finish_X 120
  bkg @ 10 -2 0.3
  LP_Factor(26.6)
  CuKa5(0.0001)
  la 1 lo 1.5406 lh 0.5
  Rs 217.5
  str
    phase_name "P" space_group "P 1"
    a @ 5.0 min 4.9 max 5.1 b @ 6.0 c @ 7.0 al 90 be 90 ga 90
    scale = sc; : 0.001
    weight_percent 100
    TCHZ_Peak_Type(!u, 0.01, !v, 0, !w, 0.01, !z, 0, !x, 0.05, !y, 0.02)
    str_hkl_angle ang1 1 0 0
    prm p1 0.8 min 0.0001 max 2
    scale_pks = Multiplicities_Sum(((p1^2 Cos(ang1)^2 + Sin(ang1)^2 / p1)^(-1.5)));
    site A1 x @ 0.1 y 0 z 0 occ Ca+2 1 beq bA 0.5
    site A2 x 0.5 y 0 z 0 occ O 1 beq bA 0.5
    site A3 x 0.5 y 0.5 z 0 occ O 1 beq 0.4 u11 0.01 u22 0.01 u33 0.01 u12 0 u13 0 u23 0
'''
_INSTRUMENT = rx.Instrument.debye_scherrer(wavelength=1.5406)


_MAGNETIC = (_STR.replace("P 1", "P m m n").replace("a 5.0 b 6.0", "a 5.0 b 5.5")
             .replace('space_group "P m m n"', 'space_group "P 1" mag_space_group "1.1"')
             .replace("occ Ca+2 1 beq 0.5", "occ Mn+2 1 beq 0.5 mlx 0.2 mly 0 mlz 0 mg 2"))


def _both(model, notes):
    """Everything the public conversions make of a model."""
    ties = TopasConstraints()
    built = [_dumped(to_structure(model, aniso=True, diagnostics=notes,
                                  constraints=ties)), repr(ties)]
    if model.lp_factor is not None or model.neutron:
        built.append(_dumped(to_structure(model, aniso=True, scale="rietx")))
    if model.tchz:
        built.append(to_instrument(model, _INSTRUMENT, diagnostics=notes).model_dump())
    return built


def _bank(model, notes):
    return [_dumped(x) for x in topas_tof.to_tof_refinement(
        model, dataset=0, two_theta_bank_deg=90.0, diagnostics=notes)]


_NO_INSTRUMENT = ("the caller's Instrument states it: a Structure has none, and the "
                  "value stays on the model")
_NO_PATTERN = "the caller brings the pattern, and the value stays on the model"
_FLAG = ("nearly every file refines its parameters, and what a plan does with a "
         "file's flag is WP-2341's; the flag stays on the model")
_FOR_TOF = "to_tof_refinement builds from it, and the bank's rows are below"

_FATES = {
    "TopasModel": {
        "phases": "carried",
        "path": "named",
        "wavelength": "named",     # which K a preset sets at it
        "anode": "the beam's wavelength where the file states none, as a macro does",
        "emission_macro": _NO_INSTRUMENT,
        "emission_lines": "what the file states, line by line; the conversions read "
                          "them sorted by dataset, off _profiles",
        "_profiles": "carried",
        "goniometer_radius_mm": "the one value of secondary_radii, which is carried",
        "geometry": _NO_INSTRUMENT,
        **dict.fromkeys(("r_wp", "gof", "r_wp_all", "gof_all"), _FIGURE),
        "n_datasets": "refused",
        "data_files": _NO_PATTERN,
        "background_terms": _NO_INSTRUMENT,
        "background_refined": _FLAG,
        "skipped_blocks": "refused",
        "coverage": "refused",
        "time_of_flight": "refused",
        "tof_banks": _FOR_TOF,
        "symbols": "carried",
        "neutron": "carried",
        "lp_factor": "carried", "_lp_calls": "refused",
        "tchz": "carried",
        "secondary_radii": "carried",
        "secondary_radius_datasets": "refused",
        "phase_datasets": "the names to_instrument(phase=) accepts, for a caller "
                          "who passes one",
        "radius_unread": "refused",
        "_unread": "the reason a refusal quotes, where a value was not read",
        "_ranges": "the angles to_instrument judges a width at; it moves nothing where "
                   "every width is positive",
        "_found": "named",
    },
    "TopasPhase": {
        **dict.fromkeys(("name", "space_group", "cell", "cell_limits", "sites",
                         "scale", "stated", "preferred_orientation"), "carried"),
        "weight_percent": "the run's own fraction; rietx computes one from the scale",
        "vary": _FLAG,
        "dataset": "it says which pattern the phase belongs to, and dataset= selects",
        "mag_space_group": "carried",
    },
    "TopasSite": {
        **dict.fromkeys(("label", "species", "x", "y", "z", "occupancy", "beq", "adps",
                         "moment", "stated"), "carried"),
        "vary": _FLAG,
        "mag_only": "coverage refuses the keyword; the field says which phase is the "
                    "magnetic half of another",
    },
    "SkippedBlock": {
        "lacked": "the build refuses the block, and its message quotes this",
        "n_sites": "refused",
        "cell": "refused",
        "scale": "the block's refusal rests on its cell and its sites",
        "weight_percent": "the block's refusal rests on its cell and its sites",
        "_unread": "what the block's refusal quotes beside its cell and its sites",
        "_hidden_site": "refused",
    },
    "TopasEmissionLine": dict.fromkeys(("area", "wavelength", "lo_ref"),
                                       _NO_INSTRUMENT),
    "TopasTCHZ": {
        "args": "the call's text, which a refusal quotes; values holds the numbers",
        "values": "carried",
        "vary": _FLAG,
        "phase": "refused",
        "dataset": "refused",
    },
}

#: What to plant where the value's kind does not say.
_PLANTS = {
    ("TopasModel", "phases"): lambda v: [v[0], v[0]],
    ("TopasModel", "emission_lines"): lambda v: [],
    ("TopasModel", "geometry"): "debye_scherrer",
    ("TopasModel", "r_wp_all"): lambda v: [1.0],
    ("TopasModel", "gof_all"): lambda v: [1.0],
    ("TopasModel", "data_files"): lambda v: ["b.xy"],
    ("TopasModel", "skipped_blocks"): lambda v: [
        topas.SkippedBlock("phase_name", 1, {"a": 4.0})],
    ("TopasModel", "coverage"): lambda v: coverage.classify({"rigid": {"P"}}),
    ("TopasModel", "time_of_flight"): lambda v: {0: ("TOF_LAM",)},
    ("TopasModel", "tof_banks"): lambda v: {0: topas_tof.TopasTOFBank(0)},
    ("TopasModel", "symbols"): lambda v: {},
    ("TopasModel", "tchz"): lambda v: [dataclasses.replace(
        v[0], values=(0.02, *v[0].values[1:]))],
    ("TopasModel", "secondary_radii"): lambda v: [240.0],
    ("TopasModel", "secondary_radius_datasets"): lambda v: [1],
    ("TopasModel", "phase_datasets"): lambda v: {},
    ("TopasModel", "radius_unread"): lambda v: [(200.0, 240.0)],
    ("TopasModel", "_unread"): lambda v: {"x": "a reason"},
    ("TopasModel", "_profiles"): lambda v: [(0, ((1.7890, 2.0),))],
    ("TopasModel", "_lp_calls"): lambda v: [*v, (0, "LP_Factor(90)", 90.0)],
    ("TopasModel", "_ranges"): lambda v: {0: (0.0, 180.0)},
    ("TopasModel", "_found"): lambda v: topas_left_out.Found(
        [topas_left_out.Statement("exclude", "", 0, "exclude 20 30")]),
    ("TopasPhase", "cell"): lambda v: {**v, "a": 5.05},
    ("TopasPhase", "cell_limits"): lambda v: {},
    ("TopasPhase", "sites"): lambda v: v[:1],
    ("TopasPhase", "vary"): lambda v: {},
    ("TopasPhase", "stated"): lambda v: {},
    ("TopasPhase", "dataset"): None,
    ("TopasPhase", "mag_space_group"): "2.4",
    ("TopasPhase", "preferred_orientation"): lambda v: ((0, 0, 1), 0.8),
    ("TopasSite", "adps"): lambda v: dict.fromkeys(topas._ADP_KEYS, 0.01),
    ("TopasSite", "moment"): lambda v: {**v, "mlx": 0.4},
    ("TopasSite", "vary"): lambda v: {},
    ("TopasSite", "stated"): lambda v: {},
    ("SkippedBlock", "cell"): lambda v: {"a": 4.0},
    ("SkippedBlock", "scale"): 2.0, ("SkippedBlock", "weight_percent"): 2.0,
    ("SkippedBlock", "_unread"): lambda v: ["a value"],
    ("TopasTCHZ", "args"): lambda v: ("other", *v[1:]),
    ("TopasTCHZ", "values"): lambda v: (0.02, *v[1:]),
    ("TopasTCHZ", "vary"): lambda v: (True, *v[1:]),
}
_PLANTS |= {("TopasTOFBank", k): v for k, v in {
    "constructs": lambda v: (), "sources": lambda v: {}, "refused": lambda v: [("x", "y")],
    "calibration": lambda v: {**v, "difa": rx.Parameter(value=-4.0)},
    "profile": lambda v: {**v, "alpha0": rx.Parameter(value=0.7)},
    "background": lambda v: [rx.Parameter(value=3.0)], "ends": lambda v: (1.0, 2.0),
    "tof_lam": 0.002, "extra_x": lambda v: (1.0, 1.0), "flagged": lambda v: {},
    "held": lambda v: [], "unread": lambda v: {"start_X": "`start_X LO`"}}.items()}
_BANK_FATES = {
    **dict.fromkeys(("calibration", "profile", "background"), "carried"),
    "refused": "refused", "held": "named",
    "dataset": "the key the bank is found by in tof_banks, and the caller gives it",
    "constructs": "what makes the dataset time of flight, for a refusal to quote",
    "sources": "it says which statement each coefficient came from, for a reader",
    "lorentz_d4": "it is folded into the profile's coefficients at read",
    **dict.fromkeys(("start_x", "finish_x", "ends"), _NO_PATTERN),
    "unread": "what the file states for an end that does not read, for a refusal to quote",
    "tof_lam": "TOPAS's nominal width of the emission line, which adds no broadening",
    "extra_x": "how far outside the range the run generates its reflections",
    "flagged": "held names the same flags by the coefficient each moves",
}
#: Which model a field is planted on, where it is not the first.
_ON = {("TopasSite", "moment"): "magnetic", ("TopasPhase", "mag_space_group"): "magnetic"}


@pytest.fixture(scope="module")
def models(tmp_path_factory):
    directory = tmp_path_factory.mktemp("inp")
    out = {}
    for name, text in {"first": _MODEL, "magnetic": _MAGNETIC,
                       "bank": _HEAD + "  bkg @ 10 1\n" + _PHASE + _SHAPE}.items():
        path = directory / f"{name}.inp"
        path.write_text(text, encoding="utf-8")
        out[name] = read_topas_inp(path)
    # a block with neither a cell nor a site is skipped and builds
    out["first"] = dataclasses.replace(
        out["first"], skipped_blocks=[topas.SkippedBlock("phase_name", 0)])
    return out


def test_the_equation_the_reader_takes_is_no_unread_call(models):
    """Before, a March-Dollase that was read was also reported as an undefined
    ``Multiplicities_Sum(…)``."""
    assert models["first"].phases[0].preferred_orientation is not None
    assert models["first"].coverage.unread_calls == ()


def test_every_field_the_reader_parses_is_sorted(models):
    """A new record or field fails here until somebody decides where it goes."""
    classes = _classes(topas, "Topas") | {"SkippedBlock"}
    assert set(_FATES) == classes
    found = _first_paths(models["first"], classes)
    for name, fates in _FATES.items():
        assert set(fates) == {f for c, f in found if c == name}, name
    assert set(_BANK_FATES) == {
        f.name for f in dataclasses.fields(topas_tof.TopasTOFBank)}


@pytest.mark.parametrize("row", [(c, f) for c in _FATES for f in _FATES[c]],
                         ids=lambda r: ".".join(r))
def test_the_reader_does_with_each_field_what_the_table_says(models, row):
    model = models[_ON.get(row, "first")]
    assert _outcome(_both, model)[2] is None
    path = _first_paths(model, set(_FATES))[row]
    plant = _PLANTS.get(row, _other)
    _check(_FATES[row[0]][row[1]], _measure(_both, model, path, plant))


@pytest.mark.parametrize("name", _BANK_FATES)
def test_the_reader_does_with_each_field_of_a_bank_what_the_table_says(models, name):
    model = models["bank"]
    assert _outcome(_bank, model)[2] is None
    path = _first_paths(model, {"TopasModel", "TopasTOFBank"})["TopasTOFBank", name]
    _check(_BANK_FATES[name], _measure(
        _bank, model, path, _PLANTS.get(("TopasTOFBank", name), _other)))
