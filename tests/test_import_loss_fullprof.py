"""What the FullProf reader does with everything a ``.pcr`` states (WP-1911).

``test_import_loss.py`` asks this of the other readers. A ``.pcr`` has no
keywords, so a column of a line is its key:

* **The columns.** Each has one row in ``fullprof.COLUMN_STANCES``, and each row
  is measured by writing another number in that column of a file.
* **The fields.** Each field of the parsed model has a row below, measured by
  planting another value.
"""

from __future__ import annotations

import dataclasses
import re
from pathlib import Path

import pytest

import rietx as rx
from rietx.io.projects import fullprof
from rietx.io.projects.coverage import Stance
from rietx.io.projects.fullprof import (
    COLUMN_STANCES,
    ParameterLimit,
    SoftMomentConstraint,
    Value,
    read_fullprof_pcr,
    to_instrument,
    to_joint_refinement,
    to_structure,
)
from rietx.io.projects.import_loss import CODE_INTENSITY, CODE_SETTING
from tests.fullprof_npr7 import joint_file
from tests.test_import_loss import (
    _COUNT,
    _FIGURE,
    _LABEL,
    _check,
    _classes,
    _dumped,
    _first_paths,
    _measure,
    _other,
    _outcome,
)
from tests.test_projects_fullprof import _pcr, _phase
from tests.test_projects_fullprof_magnetic import _magnetic, _nuclear

_NEUTRON = rx.Instrument.constant_wavelength_neutron(2.0771)
_NAMED = (CODE_INTENSITY, CODE_SETTING)


# --- the texts --------------------------------------------------------------


@pytest.fixture(scope="module")
def texts(tmp_path_factory):
    """One nuclear phase, and one with its moments in a second phase."""
    directory = tmp_path_factory.mktemp("pcr")

    def text(name, *phases):
        # Asy1 is the empirical asymmetry, which to_instrument refuses
        return _pcr(directory, name, *phases).read_text(encoding="utf-8").replace(
            "0.02000  0.00000  0.00000  0.00000  0.03000",
            "0.00000  0.00000  0.00000  0.00000  0.03000")
    return {"nuclear": text("n.pcr", _phase()),
            "magnetic": text("m.pcr", _nuclear(), _magnetic())}


@pytest.fixture
def read(tmp_path):
    """``text -> model``."""
    def read(text):
        path = tmp_path / "one.pcr"
        path.write_text(text, encoding="utf-8")
        return read_fullprof_pcr(path)
    return read


def _put(text, header, column, value, *, below=1, nth=0):
    """``text`` with number ``column`` of the line ``below`` a comment changed."""
    lines = text.split("\n")
    at = [i for i, line in enumerate(lines) if re.match(header, line)][nth] + below
    words = lines[at].split()
    words[column] = str(value)
    lines[at] = "  " + "  ".join(words)
    return "\n".join(lines)


def _notes(model, **kw):
    """``{code: message}`` of the two import-loss notes a build gives."""
    notes = []
    to_structure(model, diagnostics=notes, **kw)
    return {d.code: d.message for d in notes if d.code in _NAMED}


def _both(model, notes):
    built = [_dumped(to_structure(model, diagnostics=notes))]
    built.append(to_instrument(model, _NEUTRON, diagnostics=notes).model_dump())
    return built


# --- the columns ------------------------------------------------------------

#: ``level: (comment line, first number, the columns in order)``
_LINES = {
    "control": (r"!Job Npr", 0, fullprof._CONTROL_FIELDS),
    "output": (r"!Ipr Ppl", 0, fullprof._OUTPUT_FIELDS),
    "pattern": (r"! Lambda1", 0, fullprof._PATTERN_FIELDS),
    "cycles": (r"!NCY", 0, fullprof._CYCLE_FIELDS),
    "phase": (r"!Nat Dis", 0, fullprof._PHASE_FIELDS),
    "scale": (r"!  Scale", 0, (*fullprof._SCALE_COLUMNS, "strain_model")),
    "width": (r"!       U ", 0, (*fullprof._WIDTH_COLUMNS, "size_model")),
    "cell": (r"!     a  ", 0, fullprof._CELL_COLUMNS),
    "asymmetry": (r"!  Pref1", 0, fullprof._ASYM_COLUMNS),
    "atom": (r"!Atom   Typ       X", 2, (*fullprof._ATOM_COLUMNS, "in", "fin", "n_t",
                                         "spc")),
}
_LINE_19_1 = "!Jvi Jdi Hel\n0 0 0 0 0 0 1.0 0.0 0.0 0.0 0 0 0 0\n"
_MORE_COLUMNS = (*fullprof._SINGLE_MORE_FIELDS, *fullprof._SINGLE_MORE_EXTRA)


def _with_line_19_1(text):
    text = _put(text, r"!Nat Dis", 14, 1)
    return text.replace("P 42/m n m  ", _LINE_19_1 + "P 42/m n m  ", 1)


def _polynomial(text):
    """The points replaced by the two lines of an ``Nba = 0`` background."""
    text = _put(text, r"!Job Npr", 3, 0)
    text = re.sub(r"(!2Theta/TOF.*\n)(.*\n){2}", r"\1", text)
    return re.sub(r"(!  Zero .*\n.*\n)", r"\g<1>90.0 1.0 0 0 0 0\n0 0 0 0 0 0\n", text)


def _with_broadening(text):
    """``Str1`` along an axis of Strain-Model 7, and ``LorSiz`` along one of
    Size-Model 1 (LINES 36 to 38)."""
    text = _with_line_19_1(text)
    for column, value in ((3, 0.1), (6, 7)):
        text = _put(text, r"!  Scale", column, value)
    for column, value in ((6, 0.1), (7, 1)):
        text = _put(text, r"!       U ", column, value)
    return re.sub(r"(!  Pref1.*\n.*\n.*\n)",
                  r"\g<1>! axis\n1 0 0\n! axis\n0 0 1\n! xi\n0.5 0.0\n", text)


def _with_quartic(text):
    """Strain-Model 2 under ``Str = 1``: nine S_HKL on two lines."""
    text = _put(text, r"!Nat Dis", 9, 1)
    text = _put(text, r"!  Scale", 6, 2)
    return re.sub(r"(!  Pref1.*\n.*\n.*\n)",
                  r"\g<1>! 37\n0.1 0 0 0 0\n0 0 0 0 0\n0 0 0 0\n0 0 0 0\n! 38\n0.5 0.0\n",
                  text)


def _march(text):
    """Nor 1 with Pref1 0.8: a March coefficient that is on."""
    return _put(_put(text, r"!Job Npr", 6, 1), r"!  Pref1", 0, 0.8)


#: What a file needs before the column acts.
_BEFORE = {
    ("control", "nor"): lambda t: _march(t),
    ("control", "npr"): lambda t: _put(t, r"!Nat Dis", 13, 0),
    ("pattern", "asylim"): lambda t: _put(t, r"!  Pref1", 2, 0.02),
    ("scale", "shape1"): lambda t: _put(t, r"!Nat Dis", 13, 5),
    ("asymmetry", "pref2"): lambda t: _march(t),
    ("pattern", "bkpos"): _polynomial,
    # Ilo 3 states the polarisation, and Lambda2 needs a weight
    ("pattern", "rpolarz"): lambda t: _put(
        _put(_xray(t), r"!Job Npr", 9, 3), r"! Lambda1", 5, 1),
    ("pattern", "cthm"): lambda t: _xray(t),
    ("pattern", "lambda2"): lambda t: _xray(t),
    ("pattern", "ratio"): lambda t: _put(_xray(t), r"! Lambda1", 1, 2.09),
    **{("cycles", c): lambda t: t[:t.index("!  2Th1/TOF1")]
       for c in ("thmin", "thmax")},
    **{("phase", c): _march for c in ("pr1", "pr2", "pr3")},
    ("scale", "strain_model"): lambda t: _put(t, r"!  Scale", 3, 0.1),
    ("width", "size_model"): lambda t: _put(t, r"!       U ", 6, 0.1),
}
#: What to write where the number plus one is not a value of the column.
_WRITE = {
    ("control", "job"): 0, ("control", "npr"): 5, ("control", "nor"): 0,
    ("scale", "shape1"): 0.3, ("asymmetry", "pref2"): 0.3, ("control", "ias"): 1,
    ("phase", "irf"): -1, ("phase", "npr"): 5, ("phase", "jbt"): 10,
    ("phase", "str"): 1, ("pattern", "cthm"): 0.5, ("pattern", "ratio"): 0.4,
    ("pattern", "rpolarz"): 0.5, ("pattern", "lambda2"): 2.09,
    ("pattern", "mur2"): 0.5, ("asymmetry", "pref1"): 0.5,
    ("atom", "x"): 0.1, ("atom", "y"): 0.1, ("atom", "z"): 0.2,
    ("atom", "occ"): 0.4, ("cell", "a"): 5.5, ("cell", "b"): 5.5,
}


def _xray(text):
    return _put(text, r"!Job Npr", 0, 0)


def _written(text, level, column):
    """``(the file, the file with that column changed)``."""
    header, first, columns = _LINES[level]
    at = first + columns.index(column)
    before = _BEFORE.get((level, column), lambda t: t)(text)
    line = next(i for i, x in enumerate(before.split("\n")) if re.match(header, x))
    old = float(before.split("\n")[line + 1].split()[at])
    new = _WRITE.get((level, column), old + 1)
    new = int(new) if float(new).is_integer() else new
    return before, _put(before, header, at, new)


def _fate(read, before, after, *, instrument):
    def build(text, notes):
        model = read(text)
        built = [_dumped(to_structure(model, diagnostics=notes))]
        if instrument:
            other = (_NEUTRON if model.job else
                     rx.Instrument.debye_scherrer(wavelength=2.0771))
            built.append(to_instrument(model, other, diagnostics=notes).model_dump())
        return built
    assert _outcome(build, before)[2] is None
    return _measure(build, before, (), after)


def _stance_holds(read, before, after, stance):
    alone = _fate(read, before, after, instrument=False)
    if stance is Stance.READ:
        assert "silent" != (alone if alone != "silent" else _fate(
            read, before, after, instrument=True))
    else:
        assert alone == {Stance.REPORTED: "named", Stance.REFUSED: "refused",
                         Stance.IGNORED: "silent"}[stance]


@pytest.mark.parametrize("level, column", [
    (level, column) for level, (_, _, columns) in _LINES.items()
    for column in columns])
def test_a_column_does_what_its_row_says(texts, read, level, column):
    before, after = _written(texts["nuclear"], level, column)
    _stance_holds(read, before, after, COLUMN_STANCES[level][column][0])


@pytest.mark.parametrize("column", _MORE_COLUMNS)
def test_a_column_of_line_19_1_does_what_its_row_says(texts, read, column):
    before = _with_line_19_1(texts["nuclear"])
    after = _put(before, r"!Jvi Jdi", _MORE_COLUMNS.index(column), 2)
    [stance] = {COLUMN_STANCES[level][column][0] for level in ("more", "phase")
                if column in COLUMN_STANCES[level]}
    _stance_holds(read, before, after, stance)


@pytest.mark.parametrize("base, header, below, at, column", [
    (_with_broadening, r"!  Pref1", 4, i, f"sz{i + 1}") for i in range(3)] + [
    (_with_broadening, r"!  Pref1", 6, i, f"st{i + 1}") for i in range(3)] + [
    (_with_broadening, r"!  Pref1", 8, 0, "xi")] + [
    (_with_quartic, r"!  Pref1", 4 + 2 * row, at, name)
    for row, names in enumerate(fullprof._STRAIN_QUARTIC_LINES[2])
    for at, name in enumerate(names)])
def test_a_broadening_column_does_what_its_row_says(texts, read, base, header, below,
                                                    at, column):
    before = base(texts["nuclear"])
    _stance_holds(read, before, _put(before, header, at, 2, below=below),
                  COLUMN_STANCES["broadening"][column][0])


@pytest.mark.parametrize("column", [*fullprof._MAGNETIC_COLUMNS, "mag", "vek",
                                    *fullprof._MAGNETIC_CONTINUATION])
def test_a_column_of_a_magnetic_site_does_what_its_row_says(texts, read, column):
    more = fullprof._MAGNETIC_CONTINUATION
    below, at = ((4, more.index(column)) if column in more else (2, 2 + (
        "mag", "vek", *fullprof._MAGNETIC_COLUMNS).index(column)))
    after = _put(texts["magnetic"], r"!Atom   Typ  Mag", at, 0.5 if "m" in column
                 and column != "mag" else 2, below=below)
    _stance_holds(read, texts["magnetic"], after, COLUMN_STANCES["magnetic"][column][0])


def test_every_column_the_reader_names_has_one_row():
    """Both ways, off the reader's own field tuples, so a new one is met."""
    tuples = {name: getattr(fullprof, name) for name in vars(fullprof)
              if re.fullmatch(r"_[A-Z_]+_(FIELDS|COLUMNS|EXTRA|CONTINUATION)", name)
              and isinstance(getattr(fullprof, name), tuple)}
    sorted_ = {c for columns in COLUMN_STANCES.values() for c in columns}
    assert {c for names in tuples.values() for c in names} <= sorted_
    selectors = {"strain_model", "size_model", "in", "fin", "n_t", "spc", "mag", "vek"}
    assert sorted_ - selectors <= {c for names in tuples.values() for c in names}
    assert all(why for columns in COLUMN_STANCES.values() for _, why in columns.values())


# --- numbers past the known columns ------------------------------------------


@pytest.mark.parametrize("header, below, what", [
    (r"! Lambda1", 1, "the Lambda1/Lambda2 line"),
    (r"!NCY", 1, "the NCY/Eps/Thmin line"),
    (r"!2Theta/TOF", 1, "background point 1 of 2"),
    (r"! Excluded", 1, "excluded region 1 of 1"),
    (r"!  Zero", 1, "the Zero/SyCos/SySin/Lambda line"),
    (r"!Nat Dis", 1, "phase 1's control line"),
    (r"!  Scale", 1, "phase 1 scale/shape line"),
    (r"!       U ", 1, "phase 1 U/V/W width line"),
    (r"!     a  ", 1, "phase 1 cell line"),
    (r"!  Pref1", 1, "phase 1 Pref/Asy line"),
])
def test_a_number_past_the_known_columns_is_named(texts, read, header, below, what):
    """Before, each was dropped: the walk took the columns it knew."""
    lines = texts["nuclear"].split("\n")
    at = next(i for i, line in enumerate(lines) if re.match(header, line)) + below
    for extra, said in (("0", False), ("4.25", True)):
        text = "\n".join([*lines[:at], f"{lines[at]} {extra}", *lines[at + 1:]])
        message = _notes(read(text)).get(CODE_SETTING, "")
        assert (f"4.25 at the end of line {at + 1} ({what})" in message) is said


def test_a_number_past_the_columns_of_an_atom_is_named(texts, read):
    text = texts["nuclear"].replace("0.24444   0.50000   0   0   0    1",
                                    "0.24444   0.50000   0   0   0    1   7")
    assert "7 at the end of line" in _notes(read(text))[CODE_SETTING]


def test_no_file_of_the_tests_holds_a_number_nobody_sorted(models):
    """The repository tracks no ``.pcr``, so the texts here are its files."""
    assert not list(Path(__file__).parent.joinpath("data").rglob("*.pcr"))
    assert all(model._unread == [] for model in models.values())


# --- the corrections ----------------------------------------------------------


@pytest.mark.parametrize("header, column, value, words", [
    (r"! Lambda1", 6, 0.5, "an absorption muR of 0.5"),
    (r"! Lambda1", 9, 0.5, "a second absorption 2nd-muR of 0.5"),
    (r"!Job Npr", 9, 1, "factor of the flat-plate PSD geometry (Ilo = 1)"),
    (r"!Job Npr", 9, 2, "factor of a flat plate in transmission (Ilo = 2)"),
    (r"!Job Npr", 9, -1, "no Lorentz-polarisation factor, since the data were"),
    (r"!NCY", 10, 5, "sin θ/sin(Sent0)"),
    (r"!Nat Dis", 7, -1, "Irf = -1"),
    (r"!Atom   Typ       X", 7, 1, "a subset of the symmetry operators"),
    (r"!Atom   Typ       X", 8, 4, "(In, Fin) applied to Cr"),
])
def test_a_correction_the_build_lacks_is_a_warning(texts, read, header, column, value,
                                                   words):
    """Each moves the file's own intensities, and to_structure said nothing."""
    off = _put(_put(texts["nuclear"], r"! Lambda1", 6, 0), r"! Lambda1", 9, 0)
    assert CODE_INTENSITY not in _notes(read(off))
    assert words in _notes(read(_put(off, header, column, value)))[CODE_INTENSITY]


def test_the_incident_angle_of_a_psd_goes_with_its_factor(texts, read):
    psd = _put(texts["nuclear"], r"!NCY", 9, 12.5)
    assert "PSD of 12.5°" in _notes(read(psd))[CODE_SETTING]
    assert "PSD of 12.5°" in _notes(read(_put(psd, r"!Job Npr", 9, 1)))[CODE_INTENSITY]


def test_the_satellites_of_a_nuclear_phase_are_a_warning(texts, read):
    text = _put(texts["nuclear"], r"!Nat Dis", 12, 1).replace(
        "!  2Th1/TOF1", "0.5 0 0\n11.0 0 0\n!  2Th1/TOF1", 1)
    assert "the propagation vector (0.5 0 0)" in _notes(read(text))[CODE_INTENSITY]


def test_a_soft_moment_constraint_after_a_nuclear_phase_is_named(texts, read):
    """After a magnetic phase it is refused (``magnetic_reading``)."""
    text = texts["nuclear"].replace("!  2Th1/TOF1", "Cr 3.0 0.1\n!  2Th1/TOF1", 1)
    assert "soft moment constraints on Cr" in _notes(read(text))[CODE_SETTING]


def test_a_preferred_orientation_of_the_magnetic_phase_alone_is_a_warning(texts, read):
    """The merged phase has the nuclear one's, or none."""
    alone = _put(_put(texts["magnetic"], r"!Job Npr", 6, 1), r"!  Pref1", 0, 1.0)
    text = _put(alone, r"!  Pref1", 0, 0.7, nth=1)
    assert "a preferred orientation Pref1 = 0.7 on the magnetic" in _notes(
        read(text))[CODE_INTENSITY]
    same = _put(text, r"!  Pref1", 0, 0.7)
    assert "on the magnetic" not in _notes(read(same))[CODE_INTENSITY]


# --- the settings --------------------------------------------------------------


@pytest.mark.parametrize("header, column, value, words", [
    (r"!Job Npr", 8, 1, "maximum-likelihood weights (Iwg = 1)"),
    (r"!Job Npr", 8, 2, "unit weights (Iwg = 2)"),
    (r"!       U ", 6, 0.2, "a size broadening LorSiz 0.2 of Size-Model 0"),
    (r"!  Scale", 3, 0.2, "a strain broadening Str1 0.2 of Strain-Model 0"),
    (r"!  Pref1", 2, 0.2, "a peak asymmetry Asy1 0.2 below AsyLim = 160°"),
    (r"! Excluded", 1, 10, "excluded regions 0 to 10"),
])
def test_an_unusual_setting_is_named(texts, read, header, column, value, words):
    text = _ordinary(texts["nuclear"])
    if "Excluded" in header:
        text = texts["nuclear"]
    assert words in _notes(read(_put(text, header, column, value)))[CODE_SETTING]


def _ordinary(text):
    """No absorption and no excluded region: a file with nothing unusual."""
    text = _put(_put(text, r"! Lambda1", 6, 0), r"! Lambda1", 9, 0)
    text = _put(text, r"!Job Npr", 4, 0)
    return text.replace("        0.00        9.00\n", "", 1)


def test_an_ordinary_file_gives_no_note(texts, read):
    """It states a wavelength, a zero, widths, axial divergence, a background, a
    range and refine flags on most of them, as nearly every file does."""
    model = read(_ordinary(texts["nuclear"]))
    assert model.zero_shift["zero"].vary and model.phases[0].profile["u"].vary
    assert model.background and model.fitted_range
    assert _notes(model) == {}


def test_a_polarisation_no_preset_sets_is_named(texts, read):
    """Ilo 3 is the standard factor with Rpolarz, and eq. 3.26 gives its K."""
    text = _put(_xray(_ordinary(texts["nuclear"])), r"!Job Npr", 9, 3)
    model = read(text)
    k = to_instrument(model, rx.Instrument.bragg_brentano()).source.polarization.value
    notes = []
    to_structure(model, diagnostics=notes)
    [note] = [d for d in notes if d.where == ["instrument.polarization"]]
    assert note.value == k and f"K = {k:.4g}" in note.message
    assert "fullprof.to_instrument sets it" in note.suggestion


@pytest.mark.parametrize(("lam", "cthm", "named"), [
    (1.5406, 1.0, False), (1.5406, 0.8, True), (1.5406, 0.91, True),
    (0.4131, 0.0, True), (0.4131, 0.0101, False)])
def test_the_polarisation_is_named_only_where_it_differs(texts, read, lam, cthm, named):
    """0.4131 Å is no tube's, so the preset there is a synchrotron's 0.99."""
    text = _xray(_ordinary(texts["nuclear"]))
    if lam < 1.0:
        text = _put(_put(text, r"!Job Npr", 9, 3), r"! Lambda1", 8, 0.01)
        cthm *= 1.0 if cthm == 0.0 else 100.0
    text = _put(_put(_put(text, r"! Lambda1", 0, lam), r"! Lambda1", 1, lam),
                r"! Lambda1", 5, cthm)
    assert (CODE_INTENSITY in _notes(read(text))) == named


def test_a_joint_file_names_each_pattern_apart(tmp_path):
    def absorbing(text):
        for old in ("60.000 0.0000 0.0000", "96.000 0.8000 0.0000"):
            assert old in text
            text = text.replace(old, old[:-6] + "0.5000")
        return text
    notes = []
    to_joint_refinement(read_fullprof_pcr(joint_file(tmp_path, edit=absorbing)),
             [rx.Instrument.constant_wavelength_neutron(1.91),
              rx.Instrument.bragg_brentano()], diagnostics=notes)
    said = [d for d in notes if d.code == CODE_INTENSITY]
    # the second pattern's K is on the instrument built with it
    assert not [d for d in said if "polarisation" in d.message]
    assert [f"pattern {k}:" in d.message for k, d in enumerate(said, 1)] == [True] * 2
    assert [d.where for d in said] == [[f"pattern.{k}.instrument.geometry.mu_r"]
                                       for k in (0, 1)]


# --- the fields ----------------------------------------------------------------


@pytest.fixture(scope="module")
def models(texts, tmp_path_factory):
    """One parsed file per kind of thing a row needs."""
    directory = tmp_path_factory.mktemp("model")

    def parsed(name, text):
        path = directory / f"{name}.pcr"
        path.write_text(text, encoding="utf-8")
        return read_fullprof_pcr(path)
    out = {name: parsed(name, text) for name, text in texts.items()}
    # parameter 63 is the first site's Biso
    out["limited"] = parsed("limited", _put(texts["nuclear"], r"!Atom   Typ       X",
                                            3, 631.0, below=2))
    out["limited"].parameter_limits = [ParameterLimit(
        number=63, low=0.0, high=9.0, step=0.1, ibound=0, name="Biso_Cr")]
    out["polynomial"] = parsed("polynomial", _polynomial(texts["nuclear"]))
    return {**out, "joint": read_fullprof_pcr(joint_file(directory))}


def _joint_build(model, notes):
    built = to_joint_refinement(model, [rx.Instrument.constant_wavelength_neutron(1.91),
                             rx.Instrument.bragg_brentano()], diagnostics=notes)
    return [_dumped(s) for s in built.structure], built.weights


_PARSED = _classes(fullprof, "FullProf", "FullProfJoint") | {
    "MagneticSymmetry", "ParameterLimit", "Value"}
_V = Value(value=0.5, codeword=0.0)
_PLANTS = {
    "FullProfAtom.values": lambda v: {**v, "biso": _V},
    "FullProfAtom.flags": (1.0, 4.0, 0.0, 0.0),
    "FullProfAtom.betas": {"beta11": _V},
    "FullProfAtom._occ_rounding": 0.1,
    "MagneticSymmetry.cen": 2,
    "MagneticSymmetry.magmat": 2,
    "MagneticSymmetry.ireps": 2, "MagneticSymmetry.n_bas": 2,
    "MagneticSymmetry.real_imaginary": (0, 0),
    "MagneticSymmetry.operators": lambda ops: ops[:2],
    "ParameterLimit.high": 8.0, "ParameterLimit.number": 5, "ParameterLimit.low": 0.1,
    "FullProfPhase._scale_rounding": 0.1,
    "FullProfPhase.control": lambda c: {**c, "irf": -1},
    "FullProfPhase.space_group": "P 42/m b c",
    "FullProfPhase.atoms": lambda atoms: atoms[1:],
    "FullProfPhase.magnetic": lambda m: dataclasses.replace(m, cen=2),
    "FullProfPhase.profile": lambda p: {**p, "scale": Value(7.0, 0.0)},
    "FullProfPhase.cell": lambda c: {**c, "a": Value(8.0, 0.0)},
    "FullProfPhase.propagation_vectors": [((0.5, 0.0, 0.0), (_V, _V, _V))],
    "FullProfPhase.soft_moment_constraints": [
        SoftMomentConstraint(key="M", moment=1.0, sigma=0.1)],
    "FullProfPhase.labelled_index": 5, "FullProfPhase.r_bragg": 1.0,
    "FullProfPhase.time_reversal": (1, -1),
    "FullProfPhase.distance_output": {"dist": 3.0},
    "FullProfPhase.contributes": (1, 1),
    "FullProfPhase.strain_model": 3, "FullProfPhase.size_model": 3,
    "FullProfModel.control": lambda c: {**c, "iwg": 2},
    "FullProfModel.output": lambda c: {**c, "prf": 3},
    "FullProfModel.pattern": lambda c: {**c, "mur": 0.9},
    "FullProfModel.cycles": lambda c: {**c, "sent0": 5.0},
    "FullProfModel.background": lambda b: b[:1],
    "FullProfModel.background_kind": "polynomial",
    "FullProfModel.background_coefficients": lambda c: {
        k: [Value(1.0, 631.0), *v[1:]] for k, v in c.items()},
    "FullProfModel.parameter_limits": [],
    "FullProfModel.excluded_regions": [(20.0, 21.0)],
    "FullProfModel.user_scatterers": {"CR": (5.0, None)},
    "FullProfModel.dispersion": {"Fe": (1.0, 1.0)},
    "FullProfModel.refined_parameter_count": 3,
    "FullProfModel.zero_shift": lambda z: {**z, "zero": _V},
    "FullProfModel.phases": lambda phases: phases * 2,
    "FullProfModel.fitted_range": (20.0, 90.0, 1),
    "FullProfModel.patterns": (), "FullProfModel.pattern_weights": (1.0, 3.0),
    "FullProfModel.pattern_flags": (1, 1),
    "FullProfModel.chi2": 9.0, "FullProfModel.data_file": "other.dat",
    "FullProfModel.pcr_name": "other", "FullProfModel._unread": ["4 on line 3"],
    "Value.value": 0.4321, "Value.codeword": 631.0,
}
_BISO = ("phases", 0, "atoms", 0, "values", ("key", "biso"))
#: The rows another file than ``nuclear`` answers, and where it states them.
_BASE = {
    "FullProfModel.background_coefficients": ("polynomial",
                                              ("background_coefficients",)),
    **{f"FullProfModel.{name}": ("joint", (name,))
       for name in ("patterns", "pattern_weights", "pattern_flags")},
    "FullProfPhase.contributes": ("joint", ("patterns", 0, "phases", 0,
                                            "contributes")),
    **{f"FullProfPhase.{name}": ("magnetic", ("phases", 1, name))
       for name in ("magnetic", "soft_moment_constraints", "time_reversal")},
    **{f"ParameterLimit.{f.name}": ("limited", ("parameter_limits", 0, f.name))
       for f in dataclasses.fields(ParameterLimit)},
    "FullProfModel.parameter_limits": ("limited", ("parameter_limits",)),
    **{f"Value.{name}": ("nuclear", (*_BISO, name)) for name in ("value", "codeword")},
    **{f"MagneticSymmetry.{f.name}": ("magnetic", ("phases", 1, "magnetic", f.name))
       for f in dataclasses.fields(fullprof.MagneticSymmetry)},
}
#: Nearly every file states one, and a Structure has no instrument.
_USUAL = "nearly every file states one, a structure has none, and it stays on the model"
_FATES = {
    "Value": {"value": "carried",
              "codeword": "what is refined, which a plan decides here"},
    "FullProfAtom": {
        "label": "carried", "species": "carried", "values": "carried",
        "species_raw": "named", "flags": "named", "betas": "refused",
        "_occ_rounding": "how the Occ column was rounded, which widens the check "
                         "on it and nothing else",
    },
    "MagneticSymmetry": {
        "isy": "the control line's Isy, which the reading asks",
        "cen": "refused", "magmat": "refused",
        "operators": "refused",
        "nsym": _COUNT, "laue": "the reflection list's Laue class, which the "
                                "operators state",
        "ireps": "a basis function's label, and Isy = -2 is refused",
        "n_bas": "a basis function's count, and Isy = -2 is refused",
        "real_imaginary": "a basis function's label, and Isy = -2 is refused",
    },
    "ParameterLimit": {
        "number": "carried", "low": "carried", "high": "carried",
        "step": "the step of a grid search, which is not a refinement",
        "ibound": "carried",
        "name": "the file's own name for the parameter, whose number finds it",
    },
    "FullProfPhase": {
        "index": _LABEL, "name": "carried", "control": "named",
        "space_group": "carried",
        "space_group_raw": "the symbol as the file writes it, which the full symbol "
                           "restates",
        "atoms": "carried", "magnetic": "refused",
        "profile": "carried", "cell": "refused",
        "strain_model": "the kind of a strain broadening, named with its value "
                        "where that is not zero",
        "size_model": "the kind of a size broadening, named with its value where "
                      "that is not zero",
        "propagation_vectors": "named", "soft_moment_constraints": "refused",
        "labelled_index": _LABEL, "r_bragg": _FIGURE,
        "symbol_comment": "a comment beside the symbol, whose Mag form is read "
                          "with its flags at read",
        "time_reversal": "the flags of a Mag comment, whose phase is refused by "
                         "name for them (combined_reading)",
        "distance_output": "how the run lists distances, which is a print file",
        "contributes": "which patterns the phase is in, which the views already "
                       "answer",
        "_scale_rounding": "how the Scale was printed, which widens the magnetic "
                           "match on it and nothing else",
    },
    "FullProfModel": {
        "path": "named", "title": "the comment line of the file", "chi2": _FIGURE,
        "data_file": _USUAL,
        "pcr_name": "the file's own name for itself",
        "control": "named", "pattern": "named", "cycles": "named",
        "output": "which files the run reads and writes, and in what form",
        "background": "named",
        "background_kind": "the name of Nba, which the note gives as a number",
        "background_coefficients": _USUAL,
        "parameter_limits": "carried", "excluded_regions": "named",
        "user_scatterers": "named",
        "dispersion": "a pair that differs from rietx's is refused at read",
        "refined_parameter_count": _FIGURE,
        "zero_shift": "carried", "phases": "carried", "fitted_range": "named",
        "patterns": "refused", "pattern_weights": "carried",
        "pattern_flags": "which patterns a printed list covers",
        "_unread": "named",
    },
}


def test_every_field_of_the_parsed_model_is_sorted():
    assert set(_FATES) == _PARSED
    for name in _PARSED:
        assert set(_FATES[name]) == {
            f.name for f in dataclasses.fields(getattr(fullprof, name))}


@pytest.mark.parametrize("row", [f"{c}.{f}" for c, fields in _FATES.items()
                                 for f in fields])
def test_the_reader_does_with_each_field_what_the_table_says(models, row):
    owner, name = row.split(".")
    base, path = _BASE.get(row, ("nuclear", None))
    model, build = models[base], _joint_build if base == "joint" else _both
    path = path or _first_paths(model, _PARSED)[owner, name]
    _check(_FATES[owner][name], _measure(build, model, path,
                                         _PLANTS.get(row, _other)))
