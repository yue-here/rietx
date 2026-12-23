"""WP-1007 — capabilities(), structured guard findings, and the missing exports.

Two kinds of test here, and the second is the interesting one:

* **Registry meta-tests.** Every member of every live registry must appear in its
  arm of ``capabilities()`` (the WP-0602 pattern — a restated literal union went
  stale two days after the torch backend landed). These fail when someone adds a
  backend, solver, plan, mode, anode or reader format and forgets the arm.
* **A byte-for-byte pin on the guard strings.** ``GuardReport`` used to hold
  formatted text and now holds :class:`GuardFinding` objects; the rendered form
  is a published surface (the diagnostics' messages are built from it), so the
  expected strings below are literals copied from the pre-change output, not
  re-derived from the code that produces them.
"""

from __future__ import annotations

import importlib
import json
import re
import shutil
import subprocess
import warnings
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path
from typing import get_args

import numpy as np
import pytest

import rietx as rx
from rietx._about import DIST_NAME
from rietx.backend.api import BACKEND_NAMES, EXPERIMENTAL_BACKENDS
from rietx.background.diagnostics import _KBETA
from rietx.capabilities import capabilities
from rietx.crystallography.magnetic.scattering import MAGNETIC_SOURCE_KINDS
from rietx.io.readers import PATTERN_FORMATS
from rietx.optimize.least_squares import SOLVERS
from rietx.refine import _guard_diagnostics
from rietx.schemas.common import Mode
from rietx.schemas.instrument import _RADIATIONS
from rietx.strategy.staged import PLAN_INFO, PLAN_PRESETS, GuardFinding, GuardReport


@pytest.fixture(scope="module")
def caps():
    return capabilities()


# --------------------------------------------------------- registry arms
def test_every_backend_appears_with_its_flags(caps):
    assert [b.name for b in caps.backends] == list(BACKEND_NAMES)
    by_name = {b.name: b for b in caps.backends}
    assert by_name["numpy"].available and not by_name["numpy"].experimental
    assert by_name["numpy"].requires is None
    for name in EXPERIMENTAL_BACKENDS:
        assert by_name[name].experimental, f"{name} is registered experimental"
    # availability is a property of *this* machine, not of the registry — the
    # question a backend menu needs answered and the registry cannot answer
    assert by_name["jax"].requires == "jax"
    assert isinstance(by_name["jax"].available, bool)
    # the Apple-GPU row is the only one that is not fp64 throughout
    assert by_name["torch-mps"].dtype == "float64/jacobian:float32"


def test_every_solver_mode_and_plan_appears(caps):
    assert caps.solvers == list(SOLVERS)
    assert caps.modes == list(get_args(Mode))
    assert {p.name for p in caps.plans} == set(PLAN_PRESETS)
    # the four facts come from PLAN_INFO, not restated here
    for plan in caps.plans:
        info = PLAN_INFO[plan.name]
        assert (plan.title, plan.description, plan.when_to_use) == \
               (info.title, info.description, info.when_to_use)
        assert plan.modes == list(info.modes)
    # modes is plural for a reason: profile_only is both a Le Bail plan and a
    # no-structure Rietveld one, so a one-plan-one-mode arm would be wrong
    assert len(PLAN_INFO["profile_only"].modes) == 2


def test_every_search_preset_appears_with_its_ceiling(caps):
    """WP-1042: the search_presets arm quotes the live registry, never a
    restatement — same meta-test as plans, one registry over."""
    from rietx.indexing.engines import (
        DEFAULT_SEARCH_PRESET,
        SEARCH_PRESET_INFO,
        SEARCH_PRESETS,
    )

    assert {p.name for p in caps.search_presets} == set(SEARCH_PRESETS)
    for cap in caps.search_presets:
        info = SEARCH_PRESET_INFO[cap.name]
        assert (cap.title, cap.description, cap.when_to_use) == \
               (info.title, info.description, info.when_to_use)
        assert cap.total_budget_seconds == SEARCH_PRESETS[cap.name]
        assert cap.typical_seconds == info.typical_seconds
        assert cap.default == (cap.name == DEFAULT_SEARCH_PRESET)
    # exactly one default, and it is the one index_pattern resolves
    assert sum(p.default for p in caps.search_presets) == 1


def test_the_indexing_control_vocabularies_quote_the_live_registries(caps):
    """WP-1045: the GUI form's checkboxes and selects read these arms, so a
    registered engine (or system, centring, template) missing from them is an
    engine a human cannot ask for — the same meta-test as plans and presets,
    over the four vocabularies the control surface renders."""
    from rietx.indexing.engines import (
        CENTRINGS,
        SYSTEM_ORDER,
        engine_descriptions,
    )
    from rietx.schemas.indexing import SHIFT_TEMPLATES

    assert {e.name for e in caps.indexing_engines} == \
        set(engine_descriptions())
    for cap in caps.indexing_engines:
        assert cap.description == engine_descriptions()[cap.name]
    assert caps.crystal_systems == list(SYSTEM_ORDER)  # order IS information
    assert caps.centrings == {s: list(v) for s, v in CENTRINGS.items()}
    assert caps.shift_templates == list(SHIFT_TEMPLATES)


def test_every_anode_appears_with_its_lines_and_kbeta(caps):
    assert {a.name for a in caps.anodes} == set(_RADIATIONS)
    by_name = {a.name: a for a in caps.anodes}
    for name, lines in _RADIATIONS.items():
        assert by_name[name].wavelengths == list(lines)
    # a Kα1-only entry has one line, and its Kβ is the parent anode's
    assert by_name["CuKa"].kalpha1_only is False
    assert len(by_name["CuKa"].wavelengths) == 2
    assert by_name["CuKa1"].kalpha1_only is True
    assert by_name["CuKa1"].wavelengths == [by_name["CuKa"].wavelengths[0]]
    assert by_name["CuKa1"].kbeta == by_name["CuKa"].kbeta == _KBETA["CuKa"]


def test_every_source_kind_in_the_union_appears_as_a_radiation(caps):
    """The registry here is the ``Instrument.source`` union itself.

    A source kind reachable by ``model_validate`` and absent from the arm is a
    radiation a client cannot discover — the same failure as an unlisted plan,
    one vocabulary over, and the reason ``_source_classes`` reads the annotation
    instead of restating it.
    """
    union = get_args(rx.Instrument.model_fields["source"].annotation)
    live = {get_args(cls.model_fields["kind"].annotation)[0] for cls in union}
    assert {r.kind for r in caps.radiations} == live
    assert live >= {"xray_cw", "neutron_cw"}, "both radiations must be reachable"


def test_every_extra_component_kind_in_the_union_appears_in_the_arm(caps):
    """Same rule one vocabulary over: the ``ExtraComponent`` union (WP-1102).

    A member a caller can write into ``instrument.extra_components`` and cannot
    discover from ``capabilities()`` is the unlisted-plan failure again.  Read
    off the annotation, so WP-1103's peak joins the arm by existing.

    The one-member case is the point of the assertion, not an exception to it:
    ``get_args`` reports no members for a union of one, which is exactly how
    ``radiations`` behaved before a second source kind existed.
    """
    element, = get_args(rx.Instrument.model_fields["extra_components"].annotation)
    members = get_args(element) or (element,)
    live = [get_args(m.model_fields["kind"].annotation)[0] for m in members]
    assert caps.extra_component_kinds == live
    assert "hump" in live
    # and the flag saying the seam exists agrees with the arm listing members
    assert caps.features["extra_components"] is bool(live)


def test_the_time_of_flight_arm_does_not_deny_the_joint_bank_fit(caps):
    """``capabilities()`` is the one call saying what a build can do (T-5): the
    ``neutron_tof`` arm may not tell a client that several banks as one joint
    residual are unwritten, since ``JointRefinement`` fits them."""
    arm = {r.kind: r for r in caps.radiations}["neutron_tof"]
    text = " ".join(arm.scatterer.split())
    assert "JointRefinement fits several banks" in text
    assert "several banks as one joint residual" not in text
    assert "Pawley with a free intensity per reflection" in text
    assert "Le Bail extraction on a bank is not written" in text


def test_each_radiation_reports_what_actually_differs(caps):
    """Derived predicates, so each flag flips with its own feature (WP-1037).

    Checked against the *classes* rather than against expected literals: a
    hand-written ``True`` here would be a second opinion that agreed with itself
    while the field it describes was renamed away.
    """
    from rietx.schemas.instrument import NeutronSource, Source

    by_kind = {r.kind: r for r in caps.radiations}
    for cls, kind in ((Source, "xray_cw"), (NeutronSource, "neutron_cw")):
        arm = by_kind[kind]
        assert arm.anomalous_dispersion == ("dispersion" in cls.model_fields)
        assert arm.polarization_refinable == ("polarization" in cls.model_fields)
        # harmonic support is *not* "has a harmonics field" — both classes do,
        # and only one accepts a value.  The class attribute is the one
        # authority, and ``check_harmonics`` reads the same one.
        assert arm.harmonic_contamination == cls.harmonics_supported
        # the magnetic term: the table the forward model dispatches on
        assert arm.magnetic_scattering == (kind in MAGNETIC_SOURCE_KINDS)

    # and the two disagree, which is the whole reason the arm exists
    assert by_kind["xray_cw"].anomalous_dispersion
    assert not by_kind["neutron_cw"].anomalous_dispersion
    assert by_kind["xray_cw"].harmonic_contamination is False
    assert by_kind["neutron_cw"].harmonic_contamination is True
    assert by_kind["neutron_cw"].magnetic_scattering is True
    assert by_kind["xray_cw"].magnetic_scattering is False
    # unbounded on both, for different reasons: an X-ray source declares its own
    # line list, and a neutron source can grow one at λ/n.  A source whose
    # spectrum is one wavelength and can be nothing else would report 1 — there
    # is no such class any more, which is what harmonics changed here
    assert by_kind["neutron_cw"].max_emission_lines is None
    assert by_kind["xray_cw"].max_emission_lines is None
    # every entry is documented rather than defaulting to its own discriminator
    assert all(r.title != r.kind and r.scatterer != "undocumented"
               for r in caps.radiations)


def test_each_radiation_says_whether_a_fit_estimates_its_absorption(
        caps, monkeypatch):
    """Which source kinds turn a declared radius into a µR (#1467, item 2).

    Two dispatches make the estimate.  A constant-wavelength source reads
    ``LINEAR_ATTENUATION_BY_SOURCE``, the table the fit's estimator dispatches
    on: a kind missing from it declines with
    ``refine._NO_ATTENUATION_TABLE_ESTIMATE``.  A time-of-flight bank has no
    single µ, so ``compile_tof_model`` estimates µR(λ) outside that table and
    carries it on ``CompiledTOFModel.absorption_terms``.  Every kind is
    pinned, since a flag that read ``False`` everywhere would pass a
    membership check for a table that had emptied.  The flips at the end are
    the derivation itself: taking a kind out of either live dispatch takes it
    out of the next answer, which a hand-copied list could not do.
    """
    from rietx.model.forward_tof import CompiledTOFModel
    from rietx.optimize import qpa

    by_kind = {r.kind: r for r in caps.radiations}
    assert by_kind["xray_cw"].absorption_estimable is True
    assert by_kind["neutron_cw"].absorption_estimable is True
    assert by_kind["neutron_tof"].absorption_estimable is True
    assert "neutron_tof" not in qpa.LINEAR_ATTENUATION_BY_SOURCE

    monkeypatch.delitem(qpa.LINEAR_ATTENUATION_BY_SOURCE, "neutron_cw")
    flipped = {r.kind: r for r in capabilities().radiations}
    assert flipped["neutron_cw"].absorption_estimable is False
    assert flipped["xray_cw"].absorption_estimable is True
    assert flipped["neutron_tof"].absorption_estimable is True

    monkeypatch.setattr(CompiledTOFModel, "source_kind", "not_a_source")
    flipped = {r.kind: r for r in capabilities().radiations}
    assert flipped["neutron_tof"].absorption_estimable is False
    assert flipped["xray_cw"].absorption_estimable is True


def test_the_anode_arm_says_nothing_about_a_neutron_source(caps):
    """``anodes`` is a sub-vocabulary of one radiation, which is why both arms
    exist: a client reading ``anodes`` alone would conclude this build does
    X-rays only."""
    assert all(a.wavelengths for a in caps.anodes)
    assert "neutron_cw" not in {a.name for a in caps.anodes}


def test_every_reader_format_appears_in_dispatch_order(caps):
    assert [r.name for r in caps.reader_formats] == [f.name for f in PATTERN_FORMATS]
    by_name = {r.name: r for r in caps.reader_formats}
    # the arm states what read_pattern actually sniffs, sourced from the registry
    assert "BANK" in by_name["gsas"].sniff
    assert ".cif" in by_name["pdcif"].extensions
    # and it names the reader keyword a caller has to supply *and* record
    assert by_name["pdcif"].options == ["block", "nonpositive_sigma"]
    assert by_name["xy"].options == ["axis", "nonpositive_sigma"]
    # a binary format's sniff has to say what it *refuses* too, since one of the
    # four Bruker RAW versions is recognised in order to be declined and a
    # client choosing what to offer an upload dialog reads this arm (WP-1047)
    assert "RAW4.00" in by_name["bruker_raw"].sniff
    assert by_name["bruker_raw"].options == ["scan"]
    assert PATTERN_FORMATS[0].name == "bruker_raw"       # magic bytes go first
    # every reader that can hold several measurements offers the same keyword,
    # which is what makes ``scan`` a vocabulary rather than one format's quirk
    assert {r.name for r in caps.reader_formats if "scan" in r.options} == {
        "bruker_raw", "hdf5", "gsas2_gpx", "rasx", "brml", "zip_collection", "ras", "uxd",
        "xrdml"}


def test_the_reader_option_allowlist_is_exactly_what_the_formats_take(caps):
    """``READER_OPTIONS`` and ⋃ ``fmt.options`` are one vocabulary, two halves.

    The split is what lets ``reader_options_for`` tell a **typo** (no format has
    ever heard of it — a caller error, raises) from an option this particular
    file's format does not take (normal; a UI carries a value across a change of
    file, so it is dropped and reported).  That distinction is only sound while
    the two halves agree, and nothing else would notice if one grew alone.
    """
    from rietx.io.readers import READER_OPTIONS

    union = {o for fmt in PATTERN_FORMATS for o in fmt.options}
    assert set(READER_OPTIONS) == union
    # and the arm quotes the allowlist, so a client renders every control
    assert [o.name for o in caps.reader_options] == sorted(READER_OPTIONS)
    assert all(o.kind in ("str", "int") and o.help for o in caps.reader_options)


def test_every_versioned_contract_is_a_live_value(caps):
    """Seven of them since WP-1964 — and the count is why they live in the arm.

    A contract named only in prose is a contract someone forgets to add; this
    test fails on a ``*_version`` field whose value is not the constant it
    claims to quote, and the field list below is checked against the model, so
    a seventh contract cannot arrive unnoticed either.  The sixth is the
    proof: ``INDEXING_THRESHOLDS_VERSION`` rode on every ``IndexingResult``
    for four WPs before the WP-1003 review noticed the arm did not quote it.
    """
    from rietx.gui.textdoc import FORMAT_VERSION as TEXTDOC_FORMAT_VERSION
    from rietx.history.events import EVENT_SCHEMA_VERSION
    from rietx.params.expression import GRAMMAR_VERSION
    from rietx.report.schemas import THRESHOLDS_VERSION
    from rietx.schemas.common import SCHEMA_VERSION
    from rietx.schemas.indexing import INDEXING_THRESHOLDS_VERSION
    from rietx.schemas.project import PROJECT_FORMAT_VERSION

    live = {
        "schema_version": SCHEMA_VERSION,
        "report_thresholds_version": THRESHOLDS_VERSION,
        "event_schema_version": EVENT_SCHEMA_VERSION,
        "project_format_version": PROJECT_FORMAT_VERSION,
        "textdoc_format_version": TEXTDOC_FORMAT_VERSION,
        "indexing_thresholds_version": INDEXING_THRESHOLDS_VERSION,
        "expression_grammar_version": GRAMMAR_VERSION,
    }
    declared = {name for name in type(caps).model_fields
                if name.endswith("_version") and name != "package_version"}
    assert declared == set(live), "a versioned contract is missing from the arm"
    for name, constant in live.items():
        assert getattr(caps, name) == constant
    assert caps.package_version and caps.package_version[0].isdigit()


#: Each contract whose bump notes live in ``docs/contracts/`` (WP-2233), with
#: the constant the notes describe.
_CONTRACT_NOTES = {
    "schema.md": ("rietx.schemas.common", "SCHEMA_VERSION"),
    "report-thresholds.md": ("rietx.report.schemas", "THRESHOLDS_VERSION"),
    "indexing-thresholds.md": ("rietx.schemas.indexing", "INDEXING_THRESHOLDS_VERSION"),
    "project-format.md": ("rietx.schemas.project", "PROJECT_FORMAT_VERSION"),
}

#: A note's first line: ``0.4 (WP-…)``, ``0.4 → 0.5 (…)``, ````1.1```` or
#: ``Also in 0.61``.  The last version the line names is the one it is under.
_NOTE_LEAD = re.compile(
    r"^(?:``)?(?:\d+\.\d+ → )?(?P<a>\d+\.\d+)(?:``)? \(|^Also (?:in )?(?P<b>\d+\.\d+)\b"
)


@pytest.mark.parametrize("name", sorted(_CONTRACT_NOTES))
def test_every_contract_bump_carries_its_note(name):
    """The newest note in a contract's history names the constant's value.

    A bump with no note, or a note written under a number the constant does
    not carry, fails here.  WP-1117's rule needs every bump to say what
    changed, and the notes left the source for ``docs/contracts/`` in WP-2233.
    """
    module, const = _CONTRACT_NOTES[name]
    value = getattr(importlib.import_module(module), const)
    text = (Path(__file__).resolve().parents[1] / "docs" / "contracts" / name).read_text(
        encoding="utf-8")
    named = []
    for para in text.split("\n\n"):
        m = _NOTE_LEAD.match(para)
        if m:
            named.append(m.group("a") or m.group("b"))
    assert named, f"docs/contracts/{name} has no version note"
    newest = max(named, key=lambda v: tuple(int(x) for x in v.split(".")))
    assert newest == value, (
        f"{module}.{const} is {value!r} but the newest note in docs/contracts/{name} "
        f"is under {newest!r}. Every bump adds a note there saying what a consumer "
        f"could observe changed (WP-1117); write it under {value!r}.")


def test_the_installed_distribution_resolves_under_the_name_we_ask_for(caps):
    """The one failure mode `caps.package_version[0].isdigit()` cannot see.

    Asking ``importlib.metadata.version`` for a name no distribution carries —
    a rename that missed ``pyproject.toml``, or a package directory renamed
    ahead of its reinstall — is a *successful* lookup of nothing: it raises
    ``PackageNotFoundError``, ``refine`` falls back, and ``0.0.0+dev`` is
    stamped into every result's provenance, every history header and every
    project.  The assertion above passes on it, because ``"0"`` is a digit, and
    an audit for a stale name cannot catch it either, because nothing stale is
    left behind (WP-1062).
    """
    from rietx._about import DIST_NAME
    from rietx.refine import _DEV_VERSION, _VERSION

    assert version(DIST_NAME), f"no installed distribution named {DIST_NAME!r}"
    assert _VERSION != _DEV_VERSION
    assert caps.package_version == _VERSION


def test_dunder_version_is_the_same_string_capabilities_reports(caps):
    """``rietx.__version__`` is the first thing anyone types (WP-1110 item 12).

    It raised ``AttributeError`` until WP-1110, so the only answer to "what am
    I running" was ``capabilities().package_version`` — reachable by a caller
    who already knew ``capabilities()`` existed.  Pinned as the *same object*
    rather than an equal string: a second ``importlib.metadata`` lookup here
    would be a second authority, free to disagree with the version every
    ``Provenance``, ``TreeHeader`` and ``project.json`` was stamped from.
    """
    import rietx
    from rietx.refine import _VERSION

    assert rietx.__version__ is _VERSION
    assert rietx.__version__ == caps.package_version
    assert "__version__" in rietx.__all__


# ------------------------------------------- the stamp of a stale install
# WP-1456: an editable install writes its metadata once, so a version bump
# without a reinstall stamped 1.4.0 on results of 1.6.0.dev0 code, in silence.
# ``rietx.refine`` is the *function* as an attribute of the package, hence the
# module is fetched by name.
_refine = importlib.import_module("rietx.refine")
_needs_git = pytest.mark.skipif(shutil.which("git") is None, reason="no git here")


def _source_tree(root: Path, *, name: str = DIST_NAME,
                 declared: str = "1.6.0.dev0") -> Path:
    """A source tree laid out like this one; returns its package directory."""
    package = root / "src" / name
    package.mkdir(parents=True)
    (package / "__init__.py").write_text("", encoding="utf-8")
    (root / "pyproject.toml").write_text(
        f'[project]\nname = "{name}"\nversion = "{declared}"\n', encoding="utf-8")
    return package


def _commit(root: Path) -> str:
    """``git init`` + one commit of everything, isolated from any user config."""
    empty = root.parent / f"{root.name}.gitconfig"  # not os.devnull: "nul" on Windows
    empty.write_text("", encoding="utf-8")
    # a hook running the suite exports GIT_DIR: left in, `add -A` stages into it
    env = _refine._git_env()
    env.update(GIT_CONFIG_GLOBAL=str(empty), GIT_CONFIG_NOSYSTEM="1")
    config = ["-c", "user.name=t", "-c", "user.email=t@t", "-c", "commit.gpgsign=false"]
    for args in (["init", "-q"], ["add", "-A"], ["commit", "-q", "-m", "c"]):
        subprocess.run(["git", "-C", str(root), *config, *args],
                       check=True, capture_output=True, env=env)
    return subprocess.run(["git", "-C", str(root), "rev-parse", "HEAD"], check=True,
                          capture_output=True, text=True, env=env).stdout.strip()


def _installed(monkeypatch, found: str) -> None:
    monkeypatch.setattr(_refine, "version", lambda name: found)


@pytest.mark.parametrize("layout", ["matching", "no pyproject", "another project",
                                    "unreadable pyproject", "not a src layout"])
def test_the_metadata_is_stamped_unchanged_unless_the_source_disagrees(
        layout, tmp_path, monkeypatch):
    """Every wheel install and every fresh editable install stays byte for byte.

    CI installs editable, so the matching row is the path every CI job takes,
    and ``test_skill.py`` pins the skill's version to exactly that string.
    """
    _installed(monkeypatch, "1.6.0.dev0" if layout == "matching" else "1.4.0")
    package = _source_tree(tmp_path)
    pyproject = tmp_path / "pyproject.toml"
    if layout == "no pyproject":
        pyproject.unlink()
    elif layout == "another project":  # keyed on the declared name, never the path
        pyproject.write_text('[project]\nname = "somebody-else"\nversion = "9.9"\n',
                             encoding="utf-8")
    elif layout == "unreadable pyproject":
        pyproject.write_text("[project\n", encoding="utf-8")
    elif layout == "not a src layout":  # `pip install --target vendor` in a checkout
        (tmp_path / "vendor").mkdir()
        package = package.rename(tmp_path / "vendor" / DIST_NAME)
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        stamp = _refine._resolve_version(package)
    assert stamp == ("1.6.0.dev0" if layout == "matching" else "1.4.0")


def test_a_non_normal_source_spelling_of_the_installed_version_is_not_stale(
        tmp_path, monkeypatch):
    """The build backend writes the PEP 440 normal form into the metadata."""
    pytest.importorskip("packaging")
    _installed(monkeypatch, "1.6.0.dev0")
    package = _source_tree(tmp_path, declared="1.6.0-dev0")
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        assert _refine._resolve_version(package) == "1.6.0.dev0"


def test_a_stale_install_outside_git_stamps_the_bare_source_version(
        tmp_path, monkeypatch):
    _installed(monkeypatch, "1.4.0")
    package = _source_tree(tmp_path)
    with pytest.warns(RuntimeWarning, match=r"'1\.4\.0'.*'1\.6\.0\.dev0'.*could not be read"):
        stamp = _refine._resolve_version(package)
    assert stamp == "1.6.0.dev0"


@_needs_git
def test_a_stale_install_in_git_stamps_the_source_version_and_its_commit(
        tmp_path, monkeypatch):
    """setuptools-scm's node as the local label, and its dirty word on an edit."""
    _installed(monkeypatch, "1.4.0")
    package = _source_tree(tmp_path)
    head = _commit(tmp_path)
    with pytest.warns(RuntimeWarning, match=r"'1\.4\.0'.*results will be stamped") as caught:
        stamp = _refine._resolve_version(package)
    assert stamp == f"1.6.0.dev0+g{head[:12]}"
    assert "could not be read" not in str(caught[0].message)
    (package / "untracked.py").write_text("", encoding="utf-8")  # not an edit
    with pytest.warns(RuntimeWarning):
        assert _refine._resolve_version(package) == f"1.6.0.dev0+g{head[:12]}"
    (package / "__init__.py").write_text("x = 1\n", encoding="utf-8")
    with pytest.warns(RuntimeWarning):
        assert _refine._resolve_version(package) == f"1.6.0.dev0+g{head[:12]}.dirty"


@_needs_git
def test_a_source_tree_inside_another_repository_is_not_stamped_with_its_commit(
        tmp_path, monkeypatch):
    """The outer repository's HEAD says nothing about the code that ran."""
    _installed(monkeypatch, "1.4.0")
    package = _source_tree(tmp_path / "unpacked")
    _commit(tmp_path)
    with pytest.warns(RuntimeWarning, match="could not be read"):
        assert _refine._resolve_version(package) == "1.6.0.dev0"


@_needs_git
def test_a_git_dir_pointing_elsewhere_does_not_rename_the_commit(tmp_path, monkeypatch):
    """A git hook running the suite exports ``GIT_DIR``; the stamp ignores it."""
    _installed(monkeypatch, "1.4.0")
    package = _source_tree(tmp_path / "tree")
    head = _commit(tmp_path / "tree")
    (tmp_path / "other").mkdir()
    (tmp_path / "other" / "README").write_text("another repository\n", encoding="utf-8")
    other = _commit(tmp_path / "other")
    assert other != head
    monkeypatch.setenv("GIT_DIR", str(tmp_path / "other" / ".git"))
    monkeypatch.setenv("GIT_INDEX_FILE", str(tmp_path / "other" / ".git" / "index"))
    monkeypatch.setenv("GIT_OBJECT_DIRECTORY", str(tmp_path / "other" / ".git" / "objects"))
    with pytest.warns(RuntimeWarning):
        assert _refine._resolve_version(package) == f"1.6.0.dev0+g{head[:12]}"


def test_a_missing_distribution_keeps_its_wp1062_stamp(tmp_path, monkeypatch):
    def missing(name):
        raise PackageNotFoundError(name)

    monkeypatch.setattr(_refine, "version", missing)
    with pytest.warns(RuntimeWarning, match="no installed distribution"):
        assert _refine._resolve_version(_source_tree(tmp_path)) == _refine._DEV_VERSION


def test_the_run_record_is_stamped_from_the_same_authority():
    """``meta.json`` asked ``importlib.metadata`` itself until WP-1456, and 887
    run records carried the stale number where the fix to ``_VERSION`` alone
    would never have reached them.
    """
    from rietx import runs

    assert runs._package_version() is _refine._VERSION


def test_only_refine_asks_the_metadata_for_this_distribution():
    """A third reader would be a third authority free to disagree (WP-1456).

    The pattern is the call's shape: ``version(``, ``metadata(`` or
    ``distribution(`` taking this distribution's name, spelled, imported or
    reached through ``_about``, so a renamed alias still matches. A word
    ending in one of them is another call: the PyInstaller hook's
    ``copy_metadata(DIST_NAME)`` copies the dist-info into a freeze and reads
    no version (WP-1950).
    """
    shape = re.compile(r"(?<!\w)(?:version|metadata|distribution)\(\s*(?:(?:_about\.)?DIST_NAME|"
                       rf"[\"']{re.escape(DIST_NAME)}[\"'])\s*\)")
    package = Path(_refine.__file__).parent
    readers = {path.relative_to(package).as_posix() for path in package.rglob("*.py")
               if shape.search(path.read_text(encoding="utf-8"))}
    assert readers == {"refine.py"}


def test_capabilities_survives_json(caps):
    """WP-1008 serves this verbatim, so it has to be JSON all the way down."""
    round_tripped = type(caps).model_validate_json(caps.model_dump_json())
    assert round_tripped == caps
    assert json.loads(caps.model_dump_json())["features"]["indexing"] is True


# ------------------------------------------------------------- features
def test_features_are_derived_not_asserted(caps):
    """A flag must be a predicate over the tree, not a literal.

    And the predicate's *name* must be data, because this test's first version
    was a tautology: it asserted ``features["indexing"] == hasattr(rx, "index")``
    — the very expression the flag computes — so when the export landed as
    ``index_pattern`` (WP-1024) both sides stayed ``False`` together and the
    test kept passing.  The ``is True`` lines below are what break that
    symmetry: they state what the answer *is*, not that the code equals itself.
    """
    assert caps.features["indexing"] is True
    assert caps.features["peak_picking"] is True
    assert caps.features["peak_fitting"] is True
    assert caps.features["cancellation"] is True

    # schema-shaped flags follow the schemas
    assert caps.features["stephens_strain"] == ("microstrain" in rx.Phase.model_fields)
    assert caps.features["satellites"] == (
        "propagation_vector" in rx.Phase.model_fields)
    assert caps.features["anisotropic_adp"] == ("aniso" in rx.Atom.model_fields)

    # the one default whose position changes published numbers (WP-1001)
    assert caps.features["anomalous_dispersion_default_on"] is True

    # the compiled tier (WP-1115, WP-1940), derived from the tier itself rather
    # than from a literal: two flags, because "the wheel loaded here" and "the
    # next residual will use it" are different questions and `RIETX_COMPILED=0`
    # separates them.  The reason beside them is the tier's own answer too.
    from rietx.model import compiled

    assert caps.features["compiled_kernels"] == compiled.available()
    assert caps.features["compiled_kernels_active"] == (
        compiled.enabled() and compiled.available())
    assert caps.compiled_kernels_unavailable == compiled.unavailable()
    assert (caps.compiled_kernels_unavailable is None) == compiled.available()
    assert all(isinstance(v, bool) for v in caps.features.values())


def test_every_surface_flag_names_a_real_export(caps):
    """The WP-1037 meta-test: each flag's export name, checked against an
    authority the flag itself never consults.

    ``_SURFACE_FLAGS`` is the one table both the flags and this test read, so
    the failure mode it closes — flag and test drifting *together* while the
    export is called something else — needs a third party, and ``__all__`` is
    it: a name in the table but absent from ``__all__`` fails here whether or
    not ``hasattr`` happens to find it.
    """
    from rietx.capabilities import _SURFACE_FLAGS

    missing = set(_SURFACE_FLAGS.values()) - set(rx.__all__)
    assert not missing, f"surface flags name exports not in __all__: {missing}"
    # and the table is the source: every one of its flags is served
    assert set(_SURFACE_FLAGS) <= set(caps.features)


def test_the_documented_feature_keys_are_present(caps):
    """Removing a flag is a client-visible change, so make it a loud one."""
    expected = {
        "anisotropic_adp", "preferred_orientation", "spherical_harmonics_texture",
        "stephens_strain",
        "primary_extinction", "restraints", "peak_equations", "peak_equation_tables",
        "satellites", "magnetic_moments",
        "magnetic_interchange", "surface_roughness",
        "capillary_absorption", "flat_plate_absorption", "anomalous_dispersion",
        "anomalous_dispersion_default_on", "extra_components",
        "joint_refinement",
        "sequential_series", "project_container", "background_estimation",
        "pattern_diagnostics", "peak_picking", "peak_fitting", "indexing",
        "cancellation", "report_trajectory", "powderline_recipe",
        "magnetic_determination",
        "project_readers",
        "compiled_kernels", "compiled_kernels_active",
    }
    assert set(caps.features) == expected


# ------------------------------------------------- the top-level exports
def test_the_pre_fit_calls_are_reachable_from_the_top_level():
    """``auto_background`` and ``diagnose`` are the two calls a client makes
    *before* its first fit, and this module never imported ``background`` at all
    until WP-1007 — so they were the two it had to go digging for."""
    for name in ("auto_background", "diagnose", "capabilities",
                 "PreferredOrientation", "GuardFinding"):
        assert name in rx.__all__, f"{name} missing from __all__"
        assert hasattr(rx, name)

    tt = np.arange(10.0, 60.0, 0.02)
    y = 120.0 + 40.0 * np.exp(-((tt - 30.0) / 0.1) ** 2)
    data = rx.PatternData(two_theta=tt.tolist(), intensity=y.tolist())
    diag = rx.diagnose(data, wavelength=1.5405929)
    assert diag.n_points == len(tt)
    bkg = rx.auto_background(data, diagnostics=diag).background
    # held additively or co-refined under a penalty — never subtracted
    assert bkg.kind in {"pspline", "chebyshev", "fixed+chebyshev"}


# ------------------------------------------------------- guard findings
#: (finding, the exact string v0.2–v0.6 put in the GuardReport list).  Literals
#: copied from the pre-change output — re-deriving them from the constructors
#: would test nothing.
RENDERINGS = [
    (GuardFinding.correlation("instrument.zero_shift",
                              "instrument.geometry.sample_displacement", 0.99987),
     "instrument.zero_shift ~ instrument.geometry.sample_displacement (ρ=+1.000)"),
    (GuardFinding.correlation("a", "b", -0.9912), "a ~ b (ρ=-0.991)"),
    (GuardFinding.at_bound("phases.0.atoms.0.biso"), "phases.0.atoms.0.biso"),
    (GuardFinding.background_absorption("phases.0.atoms.1.biso", 0.4612),
     "phases.0.atoms.1.biso (R²=0.46)"),
    (GuardFinding.roughness_absorption(
        "instrument.geometry.surface_roughness.b", 0.9481),
     "instrument.geometry.surface_roughness.b (R²=0.95)"),
    (GuardFinding.nonpositive_adp("phases.0.atoms.0", -1.234e-3),
     "phases.0.atoms.0 (min eigenvalue -1.23e-03 Å²)"),
    (GuardFinding.nonpositive_strain("phases.0.microstrain", 12, 43,
                                     -5.6789e-5, (0, 0, 2)),
     "phases.0.microstrain (12 of 43 reflections, worst σ²(M) -5.68e-05 at (0, 0, 2))"),
]


@pytest.mark.parametrize("finding,expected", RENDERINGS,
                         ids=[f.code for f, _ in RENDERINGS])
def test_rendered_findings_are_unchanged(finding, expected):
    assert str(finding) == expected
    assert finding.message == expected


def test_findings_carry_paths_and_a_number_instead_of_prose():
    rho = GuardFinding.correlation("a", "b", -0.9912)
    assert rho.paths == ("a", "b") and rho.value == pytest.approx(-0.9912)
    bound = GuardFinding.at_bound("x")
    assert bound.paths == ("x",) and bound.value is None  # no number to report
    r2 = GuardFinding.background_absorption("p", 0.46)
    assert r2.code == "BACKGROUND_ABSORPTION" and r2.value == pytest.approx(0.46)


def test_diagnostics_keep_their_messages_and_gain_their_paths():
    """The whole point: identical prose, and ``where`` finally populated.

    ``_guard_diagnostics`` recovered a path with ``msg.split(" ")[0]``, which
    yields nothing usable for a correlation — two paths and no leading one — so
    ``Diagnostic.where`` was **empty** on exactly the finding a GUI most wants to
    make clickable.  Measured before the change on a real degenerate fit:
    ``where == []``.
    """
    report = GuardReport(
        high_correlations=[GuardFinding.correlation(
            "instrument.zero_shift", "instrument.geometry.sample_displacement",
            0.99987)],
        at_bounds=[GuardFinding.at_bound("phases.0.scale")],
        nonpositive_adps=[GuardFinding.nonpositive_adp("phases.0.atoms.0", -1.2e-3)],
    )
    diags = _guard_diagnostics(report)
    assert [d.code for d in diags] == [
        "HIGH_CORRELATION", "BOUND_HIT", "ADP_NOT_POSITIVE_DEFINITE"]

    corr = diags[0]
    # the message is built around the pinned rendering, so ρ is formatted once
    assert corr.message == f"Correlated pair: {report.high_correlations[0]}."
    assert corr.where == ["instrument.zero_shift",
                          "instrument.geometry.sample_displacement"]
    assert diags[1].where == ["phases.0.scale"]
    assert diags[1].message == "phases.0.scale refined to its bound."
    assert diags[2].where == ["phases.0.atoms.0"]
    assert "not positive definite" in diags[2].message

    # every finding reaches a diagnostic, and the codes are one vocabulary
    assert [f.code for f in report.findings()] == [d.code for d in diags]


def test_every_finding_field_reaches_findings_and_a_diagnostic():
    """``findings()`` and ``_guard_diagnostics`` are read off the *fields*.

    The test above populates three lists, so it says nothing about a field it
    does not name.  WP-1311 added four (``nonpositive_resolution``,
    ``large_biso``, ``unsupported_resolution``, ``flat_directions``), gave each
    a writer and a diagnostic, and left ``findings()`` — whose docstring says
    "every finding" — returning ``[]`` for a report carrying only those four.
    Nothing went red, which is WP-1076's rule exactly: a declared name with a
    missing reader fails no test.  So the roster is ``dataclasses.fields``, and
    a field added without a line in either projection fails here.
    """
    import dataclasses

    from rietx.strategy.staged import GuardReport as _GR

    one = GuardFinding("PLACEHOLDER", ("phases.0.scale",), 1.0, "x")
    fields = [f.name for f in dataclasses.fields(_GR)
              if f.type == "list[GuardFinding]"]
    assert len(fields) >= 11, "field roster no longer resolves by annotation"
    for name in fields:
        report = GuardReport(**{name: [one]})
        assert report.findings() == [one], (
            f"GuardReport.{name} never reaches findings() — add it there, in "
            "the order refine._guard_diagnostics emits it")
        assert len(_guard_diagnostics(report)) == 1, (
            f"GuardReport.{name} never reaches a diagnostic — add its loop to "
            "refine._guard_diagnostics")


def test_a_finding_is_immutable_and_hashable():
    """Findings are values: a report can be deduplicated or put in a set."""
    import dataclasses

    a = GuardFinding.correlation("x", "y", 0.99)
    b = GuardFinding.correlation("x", "y", 0.99)
    assert a == b and len({a, b}) == 1
    with pytest.raises(dataclasses.FrozenInstanceError):
        a.value = 0.5
