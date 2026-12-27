"""A misspelt word in a file or on a command line is answered with the right one (WP-2421).

WP-2302 did this for the arguments of a python call (:mod:`tests.test_api_choices`).
A name is also typed into a stored document, a ``.rxt`` line, a shell command, a
recipe and a reader option.  Each class of word here is walked from the
vocabulary the package itself reads, so a new field, stage key, command or
option is covered on the day it lands.

Two failures are told apart.  A word dropped in silence is a defect: the fit
that follows is not the one asked for.  A refusal that does not name the likely
word costs a lookup.
"""

from __future__ import annotations

import copy
import json
import re
import types
import typing
from pathlib import Path

import pytest
from pydantic import ValidationError

import rietx as rx
from rietx import cli, skill
from rietx._nearmiss import near_misses
from rietx.gui import textdoc as td
from rietx.indexing.engines import (
    ASKABLE_CENTRINGS,
    CENTRINGS,
    SHIFT_TEMPLATES,
    SYSTEM_ORDER,
    SearchSpec,
    engine_names,
)
from rietx.io import instrument_profile
from rietx.io.formats.base import READER_OPTIONS
from rietx.io.recipe import RecipeError, read_recipe
from rietx.schemas import common
from rietx.schemas.common import Mode
from rietx.schemas.indexing import SearchSpecSpec
from rietx.schemas.structure import Phase
from rietx.strategy.staged import PLAN_PRESETS
from tests.test_project import _write_xye
from tests.test_refine_synthetic import perturbed_models, synthesize

pytestmark = pytest.mark.xdist_group("stored_words")

RECIPE = Path(__file__).parent / "data" / "powderline" / "example_LaB6" / "input.json"


def misspelt(word: str, vocabulary) -> str | None:
    """``word`` with one letter doubled, chosen so that ``word`` is the nearest
    of ``vocabulary``; ``None`` for a word too short to be recognised."""
    vocabulary = list(vocabulary)
    for i in range(len(word) - 1, 0, -1):
        bad = word[:i] + word[i] + word[i:]
        if bad not in vocabulary and near_misses(bad, vocabulary, n=1) == [word]:
            return bad
    return None


def cases(vocabulary):
    """``(right, wrong)`` for every word long enough to misspell."""
    vocabulary = list(vocabulary)
    return [(w, bad) for w in vocabulary if len(w) > 2 and (bad := misspelt(w, vocabulary))]


def _models(cls=common.Base):
    for sub in cls.__subclasses__():
        if sub.__module__.startswith("rietx."):
            yield sub
        yield from _models(sub)


#: a schema that admits extra fields (a run's record, read by older and newer
#: versions) has no misspelt one
MODELS = sorted({m for m in _models() if m.model_config["extra"] == "forbid"},
                key=lambda c: (c.__module__, c.__name__))

#: a field asked for by name before any other is read, with its own message
FIRST = {"HumpComponent": {"position": {"value": 5.0}}}


# ----------------------------------------------------------------------
# stored documents: every field and every fixed word of every schema
# ----------------------------------------------------------------------
@pytest.mark.parametrize("cls", MODELS, ids=lambda c: c.__name__)
def test_every_schema_names_the_field_a_misspelt_key_is_close_to(cls):
    for right, wrong in cases(cls.model_fields):
        with pytest.raises(ValidationError) as caught:
            cls.model_validate_json(json.dumps({**FIRST.get(cls.__name__, {}), wrong: None}))
        (error,) = [e for e in caught.value.errors() if e["loc"] == (wrong,)]
        assert error["type"] == "extra_forbidden"
        assert error["msg"].startswith(f"{cls.__name__} has no field {wrong!r}")
        assert repr(right) in error["msg"].partition("did you mean")[2]


def _literal_words(annotation) -> tuple[str, ...]:
    """The words of a field typed ``Literal`` or ``Literal | None``."""
    if typing.get_origin(annotation) in (typing.Union, types.UnionType):
        parts = [a for a in typing.get_args(annotation) if a is not type(None)]
        return _literal_words(parts[0]) if len(parts) == 1 else ()
    if typing.get_origin(annotation) is typing.Literal:
        return tuple(w for w in typing.get_args(annotation) if isinstance(w, str))
    return ()


LITERALS = [(c, name, words) for c in MODELS for name, f in c.model_fields.items()
            if (words := _literal_words(f.annotation))]


@pytest.mark.parametrize("cls,name,words", LITERALS,
                         ids=[f"{c.__name__}.{n}" for c, n, _ in LITERALS])
def test_every_fixed_word_of_a_schema_is_offered_for_a_misspelt_one(cls, name, words):
    for right, wrong in cases(words):
        with pytest.raises(ValidationError) as caught:
            cls.model_validate({**FIRST.get(cls.__name__, {}), name: wrong})
        messages = [e["msg"] for e in caught.value.errors() if e["loc"] == (name,)]
        # a validator of the field's own may refuse first, in its own words
        assert len(messages) == 1 and repr(right) in messages[0]


def test_a_constructor_and_an_assignment_answer_as_a_stored_document_does():
    says = "StageSpec has no field 'turnon'; did you mean 'turn_on'"
    with pytest.raises(ValidationError, match=re.escape(says)):
        rx.StageSpec(name="a", turnon=["x"])
    _, instrument = perturbed_models()
    with pytest.raises(ValidationError, match="did you mean 'zero_shift'"):
        instrument.zero_shfit = 0.1


def test_a_word_near_nothing_is_offered_nothing():
    with pytest.raises(ValidationError) as caught:
        rx.Phase.model_validate({"qqqqq": 1})
    (message,) = [e["msg"] for e in caught.value.errors() if e["loc"] == ("qqqqq",)]
    assert message == "Phase has no field 'qqqqq'"


def test_a_union_reports_the_member_that_was_meant():
    """``Instrument.background`` has no discriminator, so pydantic reported a
    dozen errors about the kinds the block is not."""
    _, instrument = perturbed_models()
    doc = json.loads(instrument.model_dump_json())
    typo = copy.deepcopy(doc)
    typo["background"]["coeffs_"] = []
    with pytest.raises(ValidationError) as caught:
        rx.Instrument.model_validate(typo)
    assert caught.value.error_count() == 1
    typo = copy.deepcopy(doc)
    typo["background"]["kind"] += "s"
    with pytest.raises(ValidationError) as caught:
        rx.Instrument.model_validate(typo)
    (error,) = caught.value.errors()
    assert error["loc"] == ("background", "kind")
    assert f"did you mean {doc['background']['kind']!r}" in error["msg"]


# ----------------------------------------------------------------------
# a project on disk
# ----------------------------------------------------------------------
@pytest.fixture(scope="module")
def pattern_file(tmp_path_factory):
    return _write_xye(tmp_path_factory.mktemp("words") / "s.xye", synthesize())


@pytest.fixture
def project(tmp_path, pattern_file):
    structure, instrument = perturbed_models()
    return rx.Project.create(tmp_path / "w.rex", pattern=pattern_file,
                             structure=structure, instrument=instrument,
                             plan="mccusker_default")


def test_a_project_file_is_refused_in_one_line_that_names_the_word(project):
    project.save()
    path = project.path / "project.json"
    doc = json.loads(path.read_text(encoding="utf-8"))
    for stage in doc["plan"]["stages"]:
        stage["tie_axial"] = "auto"
    path.write_text(json.dumps(doc), encoding="utf-8")
    with pytest.raises(ValueError) as caught:
        rx.Project.open(project.path)
    message = str(caught.value)
    assert message.startswith(str(path)) and "\n" not in message
    assert "plan.stages.0.tie_axial: StageSpec has no field 'tie_axial'; " \
           "did you mean 'tie_axial_ratios'?" in message
    assert message.endswith(f"(and {len(doc['plan']['stages']) - 1} more)")


def test_a_history_record_is_refused_with_its_reason(project):
    path = project.path / "history.jsonl"
    text = path.read_text(encoding="utf-8")
    path.write_text(text.replace('"zero_shift"', '"zero_shfit"'), encoding="utf-8")
    with pytest.raises(ValueError, match="did you mean 'zero_shift'"):
        rx.Project.open(project.path)


# ----------------------------------------------------------------------
# an instrument profile file
# ----------------------------------------------------------------------
@pytest.fixture
def profile(tmp_path):
    _, instrument = perturbed_models()
    path = tmp_path / "i.json"
    rx.save_instrument_profile(instrument, path)
    return path


def _rewritten(path: Path, change) -> Path:
    doc = json.loads(path.read_text(encoding="utf-8"))
    change(doc)
    path.write_text(json.dumps(doc), encoding="utf-8")
    return path


def test_an_instrument_profile_names_the_file_and_the_word(profile):
    def change(doc):
        doc["instrument"]["zero_shfit"] = doc["instrument"].pop("zero_shift")

    with pytest.raises(ValueError, match="did you mean 'zero_shift'") as caught:
        rx.load_instrument_profile(_rewritten(profile, change))
    assert str(caught.value).startswith(str(profile))


def test_a_misspelt_instrument_block_is_named(profile):
    path = _rewritten(profile, lambda d: d.update(instrment=d.pop("instrument")))
    with pytest.raises(ValueError, match="no 'instrument' block; it has 'instrment'"):
        rx.load_instrument_profile(path)


def test_a_note_in_an_instrument_profile_still_loads(profile):
    """Earlier versions let any other top-level key stand, so files hold them."""
    path = _rewritten(profile, lambda d: d.update(note="LaB6, May", instruments="two"))
    assert rx.load_instrument_profile(path).source is not None
    assert instrument_profile.FORMAT_KEY in json.loads(path.read_text(encoding="utf-8"))


# ----------------------------------------------------------------------
# the .rxt text document
# ----------------------------------------------------------------------
def _messages(project, old: str, new: str) -> list[str]:
    text = td.render(project)
    assert old in text
    _, errors = td.changes(td.parse(text.replace(old, new, 1)), project)
    return [e.message for e in errors]


def _line(project, start: str) -> str:
    return next(line for line in td.render(project).splitlines()
                if line.strip().startswith(start))


def test_an_unread_word_on_a_stage_line_is_refused(project):
    """It was read as one more parameter glob and the stage ran without it."""
    stage = _line(project, "stage")
    for right, wrong in cases([*td.STAGE_KEYS, td.STAGE_FIX_WORD]):
        (message,) = _messages(project, stage, f"{stage}  {wrong} 5")
        assert repr(wrong) in message and f"did you mean {right!r}" in message
        if right != td.STAGE_FIX_WORD:
            # after a key that was read, the same word stands where a key is due
            (message,) = _messages(project, stage, f"{stage}  max_iter 5 {wrong} 5")
            assert f"did you mean {right!r}" in message
    (message,) = _messages(project, stage, stage.replace(" free ", " fre "))
    assert "did you mean 'free'" in message


def test_a_stage_word_the_plan_already_holds_is_no_error(tmp_path, pattern_file):
    """An older document's misread plan still opens, renders and is unedited."""
    structure, instrument = perturbed_models()
    odd = rx.PlanSpec(stages=[
        rx.StageSpec(name="a", turn_on=["phases.*.scale", "maxiter", "5"])])
    project = rx.Project.create(tmp_path / "odd.rex", pattern=pattern_file,
                                structure=structure, instrument=instrument, plan=odd)
    text = td.render(project)
    delta, errors = td.changes(td.parse(text), project)
    assert errors == [] and delta.is_empty()
    # and an edit elsewhere on that line does not start complaining about it
    _, errors = td.changes(td.parse(text.replace("phases.*.scale", "phases.*.cell.*")),
                           project)
    assert errors == []


@pytest.mark.parametrize("right,wrong", cases(td._KEYWORDS))
def test_an_unknown_keyword_is_one_error_that_names_the_keyword(project, right, wrong):
    text = td.render(project)
    if not re.search(rf"^{right}\b", text, re.M):
        text += f"{right}\n"
    edited = re.sub(rf"^{right}\b", wrong, text, count=1, flags=re.M)
    mine = [e.message for e in td.parse(edited).errors if repr(wrong) in e.message]
    assert len(mine) == 1 and f"did you mean {right!r}" in mine[0]
    # the rows below it are its own, and are not blamed on the block above
    assert not [e for e in td.parse(edited).errors if "indented" in e.message]


@pytest.mark.parametrize("keyword", sorted(td._WORDS_TAKEN))
def test_a_word_left_over_on_a_line_is_refused(project, keyword):
    text = td.render(project)
    # a line this project has no reason to render is typed at the end
    typed = {"guard": "guard 0.9", "peaks": "peaks 20"}.get(keyword, "")
    text = f"\n{text}{typed}\n"
    lines = [ln for ln in text.splitlines() if ln.split("#")[0].split()[:1] == [keyword]]
    bare = lines[0].split("#")[0].rstrip()
    errors = td.parse(text.replace(f"\n{lines[0]}\n", f"\n{bare} foo\n", 1)).errors
    assert any("'foo'" in e.message for e in errors)


def test_a_word_after_none_is_refused(project):
    for keyword in ("limits", "excluded"):
        line = _line(project, keyword)
        assert line.split("#")[0].split() == [keyword, "none"]
        assert _messages(project, line, f"{keyword} none foo")


@pytest.mark.parametrize("line,vocabulary", [
    ("mode {}", typing.get_args(Mode)),
    ("plan {}", PLAN_PRESETS),
    ('phase 0 "{name}" intensities {}',
     typing.get_args(Phase.model_fields["intensities"].annotation)),
])
def test_a_misspelt_choice_is_refused_as_the_call_refuses_it(project, line, vocabulary):
    old = _line(project, line.split()[0])
    name = project.refinement.structure.phases[0].name
    for right, wrong in cases(vocabulary):
        messages = _messages(project, old, line.format(wrong, name=name))
        assert any(f"did you mean {right!r}" in m for m in messages)


def test_a_misspelt_phase_header_word_is_refused(project):
    old = _line(project, "phase").split("#")[0].rstrip()
    (message,) = _messages(project, old, f"{old} intensties pawley")
    assert "did you mean 'intensities'" in message
    (message,) = _messages(project, old, "phase 0 bare")
    assert "double-quoted" in message


def test_a_misspelt_row_and_annotation_are_named(project):
    row = _line(project, "scale")
    (message,) = _messages(project, row, row.replace("scale", "sclae"))
    assert "did you mean 'phases.0.scale'" in message
    for right, wrong in cases([*td._PAIR_WORDS, *td._FLAG_WORDS]):
        (message,) = [m for m in _messages(project, row, f"{row.split('#')[0]} {wrong} 3")
                      if "unknown annotation" in m]
        assert f"did you mean {right!r}" in message


# ----------------------------------------------------------------------
# the command line
# ----------------------------------------------------------------------
@pytest.mark.parametrize("right,wrong", cases(cli.COMMANDS))
def test_an_unknown_command_names_the_command(right, wrong, capsys):
    assert cli.main([wrong]) == 2
    assert f"did you mean {right!r}" in capsys.readouterr().err


@pytest.mark.parametrize("command", sorted(cli.COMMANDS))
def test_every_option_of_every_command_is_offered(command, monkeypatch, capsys):
    class Built(Exception):
        pass

    built = []

    def stop(self, args=None, namespace=None):
        built.append(self)
        raise Built

    with monkeypatch.context() as patch:
        patch.setattr(cli.CommandParser, "parse_args", stop)
        try:
            cli.main([command])
        except Built:
            pass
    (parser,) = built
    options = [o for a in parser._actions for o in a.option_strings if o.startswith("--")]
    for right, wrong in cases(options):
        # argparse reads a unique prefix as the option, before this is reached
        with pytest.raises(SystemExit):
            parser.parse_args([wrong, *({"index": ["f"], "events": ["f"],
                                  "html": ["f", "g"]}.get(command, [])),
                               *(["--wavelength", "1.5"] if command == "index" else [])])
        assert f"did you mean {right!r}" in capsys.readouterr().err


def test_every_parser_is_the_one_that_offers():
    src = Path(rx.__file__).parent
    built = [p.relative_to(src).as_posix() for p in src.rglob("*.py")
             if "argparse.ArgumentParser(" in p.read_text(encoding="utf-8")]
    assert built == []


@pytest.mark.parametrize("flag,vocabulary", [
    ("--systems", SYSTEM_ORDER), ("--engines", engine_names()),
    ("--preset", ("quick", "full"))])
def test_index_refuses_a_word_no_search_knows(flag, vocabulary, pattern_file, capsys):
    """``--systems cubc`` searched no system and printed "no candidate cell"."""
    for right, wrong in cases(vocabulary):
        with pytest.raises(SystemExit) as caught:
            cli.main(["index", str(pattern_file), "--wavelength", "1.5", flag, wrong])
        assert caught.value.code == 2
        assert f"did you mean {right!r}" in capsys.readouterr().err


def test_the_skill_command_names_the_section_and_the_harness(tmp_path, capsys):
    for right, wrong in cases(skill.sections()):
        assert cli.main(["skill", "--print", wrong]) == 2
        assert f"did you mean {right!r}" in capsys.readouterr().err
    for right, wrong in cases(skill.HARNESSES_BY_NAME):
        assert cli.main(["skill", "--install", str(tmp_path), "--agent", wrong]) == 2
        assert f"did you mean {right!r}" in capsys.readouterr().err


# ----------------------------------------------------------------------
# a search, a reader option, a recipe
# ----------------------------------------------------------------------
@pytest.mark.parametrize("cls", [SearchSpec, SearchSpecSpec])
def test_a_search_and_its_stored_form_refuse_the_same_words(cls):
    for right, wrong in cases(SYSTEM_ORDER):
        for bad in ({"systems": (wrong,)}, {"centrings": {wrong: ("P",)}}):
            with pytest.raises(ValueError, match=f"did you mean {right!r}"):
                cls(**bad)
    for right, wrong in cases(SHIFT_TEMPLATES):
        with pytest.raises(ValueError, match=f"did you mean {right!r}"):
            cls(shift_template=wrong)
    with pytest.raises(ValueError, match="takes 'P', 'I' or 'F'"):
        cls(centrings={"cubic": ("R",)})
    good = cls(systems=SYSTEM_ORDER, centrings=ASKABLE_CENTRINGS)
    assert tuple(good.systems) == tuple(SYSTEM_ORDER)
    assert all(cls(shift_template=t).shift_template == t for t in SHIFT_TEMPLATES)


@pytest.mark.parametrize("cls", [SearchSpec, SearchSpecSpec])
def test_monoclinic_i_is_searched_when_asked_for_and_never_by_default(cls):
    """Mike, 2026-12-25 (PR #2616): the default stays P and C."""
    asked = cls(centrings={"monoclinic": ("I",)})
    default = cls()
    if cls is SearchSpecSpec:
        assert cls.model_validate_json(asked.model_dump_json()) == asked
        asked, default = asked.to_spec(), default.to_spec()
    assert asked.centrings_for("monoclinic") == ("I",)
    assert {s: default.centrings_for(s) for s in SYSTEM_ORDER} == CENTRINGS
    assert CENTRINGS["monoclinic"] == ("P", "C")
    assert {(s, c) for s in SYSTEM_ORDER for c in ASKABLE_CENTRINGS[s]
            if c not in CENTRINGS[s]} == {
                ("monoclinic", "A"), ("monoclinic", "I"),
                ("orthorhombic", "A"), ("orthorhombic", "B")}


@pytest.mark.parametrize("cls", [SearchSpec, SearchSpecSpec])
def test_a_centring_its_system_cannot_have_is_refused(cls):
    """These end in "unknown space group symbol" in mid-search."""
    for system, letter in (("cubic", "C"), ("tetragonal", "C"),
                           ("hexagonal", "R"), ("monoclinic", "B")):
        with pytest.raises(ValueError, match=f"unknown centrings.*{letter!r}"):
            cls(centrings={system: (letter,)})


def test_a_search_refuses_one_system_typed_as_a_bare_string():
    with pytest.raises(ValueError, match=re.escape("systems=['cubic']")):
        SearchSpec(systems="cubic")


def test_an_unknown_reader_option_names_the_option(pattern_file):
    for right, wrong in cases(READER_OPTIONS):
        with pytest.raises(ValueError, match=f"did you mean {right!r}"):
            rx.read_pattern(pattern_file, **{wrong: 1})


def _keys(node, path=()):
    if isinstance(node, dict):
        for key, value in node.items():
            yield (*path, key)
            yield from _keys(value, (*path, key))
    elif isinstance(node, list):
        for i, value in enumerate(node):
            yield from _keys(value, (*path, i))


#: fields of the committed recipe this reader does not read, so a misspelt one
#: loses nothing
NOT_READ = {"description", "Azimuth", "Bank", "ADP", "Multiplicity", "volume"}


def test_every_recipe_field_that_is_read_is_missed_when_misspelt():
    """The format admits extra fields, so an unread one is reported and not
    refused.  A misspelt field used to be dropped without a word."""
    doc = json.loads(RECIPE.read_text(encoding="utf-8"))
    said = [d for d in read_recipe(copy.deepcopy(doc)).diagnostics
            if "The reader knows no field" in d.message]
    assert said == []                    # the unread fields are not reported
    tried, silent = 0, []
    for path in _keys(doc):
        key = path[-1]
        if (len(str(key)) < 3 or key in NOT_READ or path[-2:-1] == ("phases",)
                or path[:-1] == ("payload", "single_peaks")):
            # a phase's name is the author's; the top-level single_peaks is
            # refused by any live entry, whatever it is called
            continue
        wrong = copy.deepcopy(doc)
        block = wrong
        for step in path[:-1]:
            block = block[step]
        bad = misspelt(key, block)
        block[bad] = block.pop(key)
        tried += 1
        try:
            found = read_recipe(wrong).diagnostics
        except RecipeError:
            continue
        if not any(d.where and d.where[0].endswith(bad) and repr(key) in d.message for d in found):
            silent.append(".".join(map(str, path)))
    assert tried > 40
    assert silent == [], silent


@pytest.mark.parametrize("argv, said", [
    (["html", "missing.json", "o.html"], "cannot read missing.json"),
    (["html", "text.txt", "o.html"], "not a RefinementResult saved as JSON"),
    (["html", "empty.json", "o.html"], "not a RefinementResult saved as JSON"),
    (["watch", "missing"], "missing is not a directory"),
    (["watch", "text.txt"], "text.txt is not a directory"),
    (["compare", "--data", "missing"], "missing is not a directory"),
    (["skill", "--install", "text.txt"], "cannot install into text.txt"),
])
def test_a_command_given_a_wrong_path_says_so_and_exits_2(
        argv, said, tmp_path, monkeypatch, capsys):
    """``events``, ``runs`` and ``gui`` refused in a line; these printed a
    traceback, and ``compare`` started its server."""
    monkeypatch.chdir(tmp_path)
    (tmp_path / "text.txt").write_text("x y z\n", encoding="utf-8")
    (tmp_path / "empty.json").write_text("", encoding="utf-8")
    try:
        code = cli.main(argv)
    except SystemExit as exc:
        code = exc.code
    assert code == 2
    assert said in capsys.readouterr().err


def test_a_page_that_cannot_be_written_says_so(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr("rietx.schemas.results.RefinementResult.model_validate_json",
                        lambda text: type("R", (), {"patterns": []})())
    monkeypatch.setattr("rietx.viz.html.write_html",
                        lambda result, out: open(out, "wb"))
    (tmp_path / "r.json").write_text("{}", encoding="utf-8")
    with pytest.raises(SystemExit) as stop:
        cli.main(["html", "r.json", "nodir/x.html"])
    assert stop.value.code == 2 and "cannot write nodir/x.html" in capsys.readouterr().err


@pytest.mark.parametrize("command", ["gui", "watch", "compare"])
def test_a_port_that_cannot_be_served_is_said_in_one_line(command, tmp_path, monkeypatch,
                                                          capsys):
    """A traceback and exit 1 until then.  The GUI takes another port when its
    own is busy, so only the range is asked of it."""
    from rietx import _http

    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("RIETX_STATE_DIR", str(tmp_path / "state"))
    with pytest.raises(SystemExit) as stop:
        cli.main([command, "--port", "99999"])
    assert stop.value.code == 2 and "99999 is not a port" in capsys.readouterr().err
    if command == "gui":
        return

    def taken(self):
        raise OSError(98, "Address already in use")

    monkeypatch.setattr(_http.http.server.ThreadingHTTPServer, "server_bind", taken)
    assert cli.main([command, "--port", "8000"]) == 2
    err = capsys.readouterr().err
    assert err.count("\n") == 1
    assert f"rietx {command}: cannot listen on port 8000: Address already in use" in err
