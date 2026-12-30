"""WP-1005 — the project container: create, open, save, and what may not drift.

Most of these are cheap (no refinement): what a project has to get right is the
*bindings* — bytes, parsed numbers, reader call, history tree — and every one of
them is checkable without solving anything.  One module-scoped fit exists to
prove the interesting half, that reopening resumes mid-history at the head.
"""

from __future__ import annotations

import json
import math
import os
import re
from pathlib import Path

import numpy as np
import pytest

import rietx as rx
from rietx import Parameter
from rietx.history.store import fingerprint
from rietx.project import PROJECT_JSON, fitted_mask
from rietx.schemas.project import PROJECT_FORMAT_VERSION
from tests.test_refine_synthetic import perturbed_models, synthesize

OUT = Path(__file__).parent / "output"

pytestmark = pytest.mark.xdist_group("project")

#: The real preset rather than a two-stage stub, because the fixture's PNG is the
#: visual gate this suite's numbers cannot be (CLAUDE.md, Tests).  A partial plan
#: converges to a *bad* fit by design — dropping the zero-shift stage alone leaves
#: a derivative-shaped residual on every peak — and a picture that always looks
#: wrong cannot show that something is.  It costs well under a second here.
SHORT = rx.PLAN_PRESETS["mccusker_default"]()

DATA = Path(__file__).parent / "data"


def _write_xye(path: Path, data: rx.PatternData, *, with_sigma: bool = True) -> Path:
    """The synthetic pattern as a file, since a project copies bytes not objects.

    ``repr`` of a float round-trips exactly, so the parsed arrays are
    bit-identical to ``data`` and the fingerprints must agree.

    The esd column is deliberately **not** √max(y,1): an esd equal to the Poisson
    fallback would make "the file's weights survived the copy" untestable, since
    losing the column entirely would produce the same numbers.  1.3× stands for
    any of the ordinary reasons a measured esd is not raw counting statistics
    (monitor normalisation, merged frames, a detector gain).
    """
    sig = 1.3 * np.sqrt(np.maximum(np.asarray(data.intensity), 1.0))
    rows = (f"{float(t)!r} {float(y)!r} {float(s)!r}" if with_sigma
            else f"{float(t)!r} {float(y)!r}"
            for t, y, s in zip(data.two_theta, data.intensity, sig))
    path.write_text("\n".join(rows) + "\n", encoding="utf-8")
    return path


@pytest.fixture(scope="module")
def pattern():
    return synthesize()


@pytest.fixture(scope="module")
def pattern_file(tmp_path_factory, pattern):
    return _write_xye(tmp_path_factory.mktemp("data") / "synth.xye", pattern)


def _create(root: Path, pattern_file: Path, **kw) -> rx.Project:
    structure, ins = perturbed_models()
    return rx.Project.create(root, pattern=pattern_file, structure=structure,
                             instrument=ins, **kw)


@pytest.fixture(scope="module")
def fitted_project(tmp_path_factory, pattern_file):
    """One real refinement inside a project, shared by the resume tests."""
    project = _create(tmp_path_factory.mktemp("fitted") / "sample.rex", pattern_file)
    result = project.fit(plan=SHORT)
    OUT.mkdir(exist_ok=True)
    result.plot(path=str(OUT / "project_container.png"))
    return project, result


# ------------------------------------------------------------------ holds
def test_a_hold_survives_reopening_the_project(tmp_path, pattern_file):
    """A promise that expires on reopen is worse than no promise (WP-1435).

    The fix rides on the model in the history node rather than in
    ``project.json`` (WP-2341), which is the split working as designed: a hold
    is model state, the document holds settings, and the head *is* the
    working state. So the assertion is on what the reopened refinement
    enforces, not on a field.
    """
    project = _create(tmp_path / "held.rex", pattern_file)
    assert project.refinement.hold("phases.0.cell.a") == ["phases.0.cell.a"]
    project.save()

    reopened = rx.Project.open(project.path)
    row = {r.path: r for r in reopened.refinement.parameters()}["phases.0.cell.a"]
    assert row.held and row.vary is False and not row.free

    # and it is still enforced, not merely remembered
    result = reopened.fit(plan=SHORT)
    blocked = {s.name: s.blocked_by_hold for s in result.stages if s.blocked_by_hold}
    # no closing stage by default since WP-2222, so the cell stage alone
    assert blocked == {"cell": ["phases.0.cell.a"]}
    assert reopened.refinement.structure.phases[0].cell.a.value == \
        project.refinement.structure.phases[0].cell.a.value


# ------------------------------------------------------------------ layout
def test_create_writes_the_documented_layout(tmp_path, pattern_file):
    project = _create(tmp_path / "s.rex", pattern_file, ui={"disclosure": "simple"})

    assert sorted(p.name for p in project.path.iterdir()) == [
        "exports", "history.jsonl", "live", "project.json", "synth.xye"]
    assert project.live_dir.is_dir() and project.exports_dir.is_dir()
    # the pattern is a byte-for-byte copy, not a re-serialisation
    assert (project.path / "synth.xye").read_bytes() == pattern_file.read_bytes()
    # the root node is the as-created model, so "undo everything" has a target
    assert len(project.history) == 1
    assert project.history.root.action.kind == "root"
    assert project.refinement._head_id == project.history.head


def test_create_refuses_to_write_over_a_project(tmp_path, pattern_file):
    _create(tmp_path / "s.rex", pattern_file)
    with pytest.raises(FileExistsError, match="open it instead"):
        _create(tmp_path / "s.rex", pattern_file)


def test_create_refuses_a_directory_a_failed_create_left_a_log_in(tmp_path, pattern_file):
    """A log holds one tree (WP-2031); before, the retry appended a second."""
    root = tmp_path / "s.rex"
    _create(root, pattern_file)
    (root / "project.json").unlink()            # as a create that raised part-way
    log = (root / "history.jsonl").read_bytes()
    with pytest.raises(FileExistsError, match="earlier create stopped part-way"):
        _create(root, pattern_file)
    assert (root / "history.jsonl").read_bytes() == log


def test_missing_pattern_file_is_named(tmp_path):
    structure, ins = perturbed_models()
    with pytest.raises(FileNotFoundError, match="pattern file not found"):
        rx.Project.create(tmp_path / "s.rex", pattern=tmp_path / "nope.xy",
                          structure=structure, instrument=ins)


# --------------------------------------------------------------- round trip
def test_document_round_trip_including_infinite_bounds(tmp_path, pattern_file):
    """±inf bounds must survive JSON, and the project's own document too.

    The bounds live in the history node here, not in ``project.json`` — which is
    the point of the split — so this exercises both files in one open.
    """
    project = _create(tmp_path / "s.rex", pattern_file, plan="mccusker_default",
                      mode="rietveld", two_theta_limits=(4.0, 22.0),
                      excluded_regions=[(7.5, 8.0)], ui={"panels": ["plot", "params"]})
    project.save()

    raw = json.loads((project.path / PROJECT_JSON).read_text(encoding="utf-8"))
    # WP-2030: the indexing controls' formula; also #193's
    # intermediate_lorentz_window_tol on the plan; 1.8 for the plan's "auto"
    # closing window, which 1.14.0 (format 1.7) refuses (#1854)
    assert raw["format_version"] == "1.8"
    assert raw["plan"]["closing_window_tol"] == "auto"
    assert raw["patterns"][0]["reader"] == "xy"

    reopened = rx.Project.open(project.path)
    assert reopened.doc.model_dump() == project.doc.model_dump()
    assert reopened.doc.ui == {"panels": ["plot", "params"]}
    assert reopened.doc.two_theta_limits == (4.0, 22.0)
    assert reopened.doc.excluded_regions == [(7.5, 8.0)]
    # the exclusion reaches the data, not just the document
    assert reopened.data.excluded_regions == [(7.5, 8.0)]
    assert reopened.data.in_range_mask().sum() < len(reopened.data.two_theta)
    # the plan is a PlanSpec and rebuilds the preset it names
    assert [s.name for s in reopened.doc.plan.to_plan().stages] == \
           [s.name for s in rx.PLAN_PRESETS["mccusker_default"]().stages]

    x = reopened.refinement.parameters()
    unbounded = [r for r in x if math.isinf(r.hi)]
    assert unbounded, "some parameters are genuinely unbounded above"
    assert all(math.isinf(r.hi) for r in unbounded)


def test_a_user_tie_survives_the_round_trip_without_a_save(tmp_path, pattern_file):
    """The constraint is model state, so the log carries it and ``save`` is idle.

    One authority per fact: ``history.jsonl`` holds the model state and its head
    *is* the working state, so a tie is on disk the moment it is declared —
    exactly as ``set_vary`` is.  Reopening must come back with the same
    parameter count, not merely the same values: a project that dropped the
    constraint would refine one parameter more than the protocol it recorded,
    and every esd it quoted afterwards would be the wrong one.
    """
    project = _create(tmp_path / "tied.rex", pattern_file)
    bisos = ["phases.0.atoms.La.biso", "phases.0.atoms.B.biso"]
    project.refinement.tie_equal(bisos)
    project.refinement.set_vary(["phases.0.atoms.*.biso"])

    reopened = rx.Project.open(project.path)
    rows = {r.path: r for r in reopened.parameters()}
    assert rows[bisos[1]].tie is not None and rows[bisos[1]].tie.user
    assert rows[bisos[1]].tie.sources == [bisos[0]]
    assert rows[bisos[0]].vary and not rows[bisos[1]].vary
    # and it is still the user's to release after the round trip
    assert reopened.refinement.untie(bisos[1]) == [bisos[1]]


def test_a_file_a_newer_rietx_wrote_says_to_upgrade(tmp_path, pattern_file):
    """The refusal named a field nobody typed, or a malformed record.  A file at
    this build's own version keeps the plain refusal."""
    root = _create(tmp_path / "s.rex", pattern_file).path

    def refusal(name: str, field: str, newer: bool) -> str:
        path = root / name
        kept = path.read_text(encoding="utf-8")
        *lines, last = kept.splitlines() if name.endswith("jsonl") else [kept]
        doc = json.loads(last)
        doc["a_later_field"] = 1
        text = json.dumps(doc)
        if newer:
            text = re.sub(rf'("{field}": ")[^"]+', r"\g<1>1.999", text)
        path.write_text("\n".join([*lines, text]) + "\n", encoding="utf-8")
        with pytest.raises(ValueError, match="a_later_field") as caught:
            rx.Project.open(root)
        path.write_text(kept, encoding="utf-8")
        return str(caught.value)

    for name, field in ((PROJECT_JSON, "format_version"), ("history.jsonl", "schema_version")):
        assert "format 1.999" in (said := refusal(name, field, newer=True)), said
        assert said.endswith("upgrade rietx to open it")
        assert "newer rietx" not in refusal(name, field, newer=False)
    rx.Project.open(root)


def test_open_accepts_the_document_path(tmp_path, pattern_file):
    project = _create(tmp_path / "s.rex", pattern_file)
    assert rx.Project.open(project.path / PROJECT_JSON).path == project.path


def test_save_never_rewrites_the_pattern_or_the_log(tmp_path, pattern_file):
    project = _create(tmp_path / "s.rex", pattern_file)
    before = {p.name: p.read_bytes() for p in project.path.iterdir() if p.is_file()}
    project.doc.ui["zoom"] = [10.0, 20.0]
    project.save()
    after = {p.name: p.read_bytes() for p in project.path.iterdir() if p.is_file()}

    assert after["synth.xye"] == before["synth.xye"]
    assert after["history.jsonl"] == before["history.jsonl"]
    assert after[PROJECT_JSON] != before[PROJECT_JSON]
    assert not list(project.path.glob("*.tmp")), "the atomic write left no debris"


def test_a_save_waits_for_a_reader_to_close_the_file(tmp_path, pattern_file, monkeypatch):
    """On Windows a watcher reading ``project.json`` blocks its replacement
    (WP-2391). Played here by an ``os.replace`` that refuses twice."""
    project = _create(tmp_path / "s.rex", pattern_file)
    real, tries = os.replace, []

    def replace(src, dst):
        tries.append(dst)
        if len(tries) <= 2:
            raise PermissionError(13, "Access is denied", str(dst))
        return real(src, dst)

    monkeypatch.setattr(os, "replace", replace)
    project.doc.ui["zoom"] = [10.0, 20.0]
    project.save()
    assert len(tries) == 3
    assert rx.Project.open(project.path).doc.ui["zoom"] == [10.0, 20.0]


# ------------------------------------------------------------- the bindings
def test_esd_column_survives_the_copy(tmp_path, pattern, pattern_file):
    """The file's esds are the weights; the Poisson fallback is *not* equivalent.

    Read the copy the project made and compare the weights it yields against the
    original file's — the reason the pattern is copied verbatim rather than
    re-serialised (CLAUDE.md, Weights).
    """
    project = _create(tmp_path / "s.rex", pattern_file)
    original = rx.read_pattern(pattern_file)
    copied = project.data

    assert project.data_ref.has_sigma is True
    assert copied.sigma is not None
    np.testing.assert_array_equal(copied.sig(), original.sig())
    # and they are not the Poisson fallback in disguise
    poisson = rx.PatternData(two_theta=copied.two_theta, intensity=copied.intensity)
    assert not np.allclose(copied.sig(), poisson.sig())


def test_a_pattern_without_esds_says_so(tmp_path, tmp_path_factory, pattern):
    plain = _write_xye(tmp_path_factory.mktemp("plain") / "noesd.xy", pattern,
                       with_sigma=False)
    project = _create(tmp_path / "s.rex", plain)
    assert project.data_ref.has_sigma is False
    assert project.data.sigma is None


def test_edited_pattern_file_is_refused(tmp_path, pattern_file):
    project = _create(tmp_path / "s.rex", pattern_file)
    copied = project.path / project.data_ref.filename
    copied.write_text(copied.read_text(encoding="utf-8") + "99.0 1.0 1.0\n",
                      encoding="utf-8")
    with pytest.raises(ValueError, match="file has changed"):
        rx.Project.open(project.path)


def test_same_bytes_parsed_differently_is_reported_as_a_reader_change(
        tmp_path, pattern_file):
    """The two digests answer different questions, and the message says which.

    Editing the recorded fingerprint while leaving the sha256 alone is exactly
    the state a reader change would produce: the bytes are what they always
    were, the numbers are not.
    """
    project = _create(tmp_path / "s.rex", pattern_file)
    doc_path = project.path / PROJECT_JSON
    raw = json.loads(doc_path.read_text(encoding="utf-8"))
    raw["patterns"][0]["fingerprint"] = "0" * 32
    doc_path.write_text(json.dumps(raw), encoding="utf-8")

    with pytest.raises(ValueError, match="parses them differently"):
        rx.Project.open(project.path)


def test_a_project_on_a_gsas_file_from_before_wp_1952_still_opens(
        tmp_path, tmp_path_factory, pattern):
    """The ``gsas`` reader dropped channels whose esd is zero or below until
    WP-1952 and now keeps them, so a project made before records a shorter
    pattern's fingerprint. It opens: the fit excludes those channels anyway.
    """
    from tests.test_readers import write_gsas_esd

    esd = pattern.sig().copy()
    esd[[100, 2000]] = 0.0
    tt = np.asarray(pattern.two_theta)
    path = write_gsas_esd(tmp_path_factory.mktemp("gsas") / "a.gsas",
                          pattern.intensity, esd.tolist(),
                          start=tt[0] * 100.0, step=(tt[1] - tt[0]) * 100.0)
    project = _create(tmp_path / "s.rex", path)
    assert len(project.data.two_theta) == len(tt)
    keep = np.ones(len(tt), dtype=bool)
    keep[[100, 2000]] = False
    old = fingerprint(np.asarray(project.data.x())[keep],
                      np.asarray(project.data.intensity)[keep])
    doc_path = project.path / PROJECT_JSON
    raw = json.loads(doc_path.read_text(encoding="utf-8"))
    raw["patterns"][0]["fingerprint"] = old
    doc_path.write_text(json.dumps(raw), encoding="utf-8")

    reopened = rx.Project.open(project.path)
    assert reopened.data.in_range_mask().sum() == len(tt) - 2


def _ins0_project_from_1_14(tmp_path, factory, pattern, options):
    """A project over an ``Ins = 0`` file whose last two counts are 0, with the
    reference and the regions 1.14.0 recorded: σ present, no region."""
    tt, y = np.asarray(pattern.two_theta), np.round(pattern.intensity)
    y[-2:] = 0.0
    path = factory.mktemp("ins0") / "a.dat"
    path.write_text("! INSTRM_0\n"
                    f" {tt[0]:.6f} {tt[1] - tt[0]:.6f} {tt[-1]:.6f}\n"
                    + "\n".join(f"{v:.0f}" for v in y) + "\n", encoding="utf-8")
    project = _create(tmp_path / "s.rex", path)
    assert not project.data_ref.has_sigma and len(project.doc.excluded_regions) == 1
    doc_path = project.path / PROJECT_JSON
    raw = json.loads(doc_path.read_text(encoding="utf-8"))
    raw["patterns"][0].update(has_sigma=True, options=options)
    raw["excluded_regions"] = []
    doc_path.write_text(json.dumps(raw), encoding="utf-8")
    return project.path, len(tt)


def test_an_ins0_project_from_1_14_gains_the_reader_s_regions_once(
        tmp_path, tmp_path_factory, pattern):
    """WP-2337: 1.14.0 kept a count of zero out by σ = 0 and recorded no region.
    The reader now returns no σ, so on opening, the region joins the project,
    or the fallback would fit those zeros at σ = 1.  Nothing is written until
    a save, and a region removed after it stays removed."""
    path, n = _ins0_project_from_1_14(tmp_path, tmp_path_factory, pattern, {})
    before = (path / PROJECT_JSON).read_bytes()

    opened = rx.Project.open(path)
    assert opened.data.in_range_mask().sum() == n - 2
    assert len(opened.doc.excluded_regions) == 1
    assert not opened.data_ref.has_sigma
    assert "PATTERN_ZERO_WEIGHT_EXCLUDED" in {
        d.code for d in opened.data_diagnostics}
    assert (path / PROJECT_JSON).read_bytes() == before

    opened.set_excluded_regions([])
    opened.save()
    assert rx.Project.open(path).data.in_range_mask().sum() == n


def test_an_ins0_project_that_asked_for_poisson_weights_keeps_its_zeros(
        tmp_path, tmp_path_factory, pattern):
    """``nonpositive_sigma="poisson"`` under 1.14.0 fitted the zeros at σ = 1,
    which the fallback still does, so no region is added (WP-2337)."""
    path, n = _ins0_project_from_1_14(tmp_path, tmp_path_factory, pattern,
                                      {"nonpositive_sigma": "poisson"})
    opened = rx.Project.open(path)
    assert opened.doc.excluded_regions == []
    assert opened.data.in_range_mask().sum() == n


def test_history_recorded_against_another_pattern_is_refused(
        tmp_path, tmp_path_factory, pattern):
    """A container may not silently rebind a tree to different data.

    ``refine.replay`` enforces this per node; a project that opened anyway would
    be the same failure one level up, and permanent rather than per call.
    """
    mine = _write_xye(tmp_path_factory.mktemp("mine") / "a.xye", pattern)
    other = _write_xye(tmp_path_factory.mktemp("other") / "b.xye",
                       synthesize(noise_seed=99))
    project = _create(tmp_path / "s.rex", mine)
    stranger = _create(tmp_path / "t.rex", other)

    (project.path / "history.jsonl").write_bytes(
        (stranger.path / "history.jsonl").read_bytes())
    with pytest.raises(ValueError, match="recorded against a different pattern"):
        rx.Project.open(project.path)


def test_missing_history_log_is_refused(tmp_path, pattern_file):
    project = _create(tmp_path / "s.rex", pattern_file)
    (project.path / "history.jsonl").unlink()
    with pytest.raises(FileNotFoundError, match="holds the model state"):
        rx.Project.open(project.path)


#: What ``model_dump_json`` wrote for a caller's ``Parameter(value=...)`` on a
#: field that declared a range, before its class inherited it (issue #204).
_BARE = {"min": "-Infinity", "max": "Infinity", "unit": None, "transform": "identity"}


def _age_log(project: rx.Project, schema: str | None, edit=None) -> Path:
    """Rewrite a project's log as a release at ``schema`` would have left it.

    ``edit`` touches each node's state dict; ``schema=None`` drops the header's
    stamp altogether.  Every node loses its own stamp, which no release before
    0.35 wrote.  The shape is the one issue #209 verified on the #206
    tree: every key present, the bounds spelled as JSON strings.
    """
    log = project.path / project.doc.history_file
    lines = []
    for line in log.read_text(encoding="utf-8").splitlines():
        rec = json.loads(line)
        if rec["record"] == "header":
            if schema is None:
                rec["header"].pop("schema_version")
            else:
                rec["header"]["schema_version"] = schema
        elif rec["record"] == "node":
            rec["node"].pop("schema_version", None)   # no release before 0.35 wrote one
            if edit is not None:
                edit(rec["node"]["state"])
        lines.append(json.dumps(rec))
    log.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return log


def _bare_biso(value: float | None = None):
    def edit(state):
        biso = state["structure"]["phases"][0]["atoms"][1]["biso"]
        biso.update(_BARE)
        if value is not None:
            biso["value"] = value
    return edit


def _bare_occ(value: float | None = None):
    """``_bare_biso`` on the occupancy, whose declared floor of 0 is what these
    repairs restore since WP-1534 left ``Atom.biso`` with a unit only (and
    WP-2002 left ``occ`` with no ceiling)."""
    def edit(state):
        occ = state["structure"]["phases"][0]["atoms"][1]["occ"]
        occ.update(_BARE)
        if value is not None:
            occ["value"] = value
    return edit


def test_a_log_written_before_206_opens_with_its_declared_bounds_back(
        tmp_path, pattern_file):
    """Issue #209's fixture: a pre-#206 document carrying an unbounded
    parameter its schema declares a range for (``biso`` then, ``occ`` since
    WP-1534).

    ``model_dump`` wrote the dropped bounds out explicitly, so on load the
    keys are all present, construction inherits nothing, and the fit would run
    unbounded again.  The reader restores the declared range and says so once
    per parameter, naming the atom and both ranges; the value stays put.
    """
    project = _create(tmp_path / "s.rex", pattern_file)
    project.refinement.set_values({"phases.0.atoms.B.occ": 0.7})   # a second node
    _age_log(project, "0.16", _bare_occ())

    reopened = rx.Project.open(project.path)
    occ = reopened.refinement.structure.phases[0].atoms[1].occ
    assert (occ.value, occ.min, occ.max) == (0.7, 0.0, float("inf"))
    for node in reopened.history.nodes.values():
        stored = node.state.structure.phases[0].atoms[1].occ
        assert (stored.min, stored.max) == (0.0, float("inf"))

    [note] = reopened.history_diagnostics
    assert (note.code, note.level, note.where) == (
        "DECLARED_RANGE_RESTORED", "info", ["phases.0.atoms.B.occ"])
    assert "(atom B)" in note.message
    assert "[-inf, inf]" in note.message
    assert "[0.0, inf]" in note.message
    assert "this history (2: n0000, n0001)" in note.message and "schema 0.17" in note.message
    assert reopened.data_diagnostics == []   # the pattern's channel stays the pattern's


def test_a_log_within_its_declared_bounds_is_untouched_byte_for_byte(
        tmp_path, pattern_file):
    """The repair walks an old log and finds nothing: no note, and every node
    re-serialises to the very line it was read from.  A log this release
    wrote is not walked at all."""
    project = _create(tmp_path / "s.rex", pattern_file)
    project.refinement.set_values({"phases.0.scale": 1e-3})
    for schema in ("0.16", rx.schemas.common.SCHEMA_VERSION):
        log = _age_log(project, schema)
        notes: list = []
        tree = rx.RefinementTree.load(log, diagnostics=notes)
        assert notes == []
        lines = [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()]
        nodes = [rec["node"] for rec in lines if rec["record"] == "node"]
        assert len(nodes) == len(tree.order) == 2
        for stored, nid in zip(nodes, tree.order):
            # exclude_unset: an aged line has no node stamp, and the field's
            # default re-serialising as null is not a change the reader made
            assert json.loads(tree.nodes[nid].model_dump_json(exclude_unset=True)) == stored


def test_an_unbounded_biso_written_after_206_is_a_choice_and_kept(
        tmp_path, pattern_file):
    """From 0.17 on, an explicit ``min=-inf`` wins at construction, so a bare
    attribute in a log written then was meant: no repair, no note."""
    project = _create(tmp_path / "s.rex", pattern_file)
    _age_log(project, "0.17", _bare_biso())
    reopened = rx.Project.open(project.path)
    biso = reopened.refinement.structure.phases[0].atoms[1].biso
    assert (biso.min, biso.max, biso.unit) == (float("-inf"), float("inf"), None)
    assert reopened.history_diagnostics == []


#: The keys of a stored ``Parameter`` since schema 0.61, which dropped
#: ``expr`` (WP-1964); 0.46 had dropped ``transform`` (WP-1938).
_PARAMETER_KEYS = {"value", "vary", "min", "max", "unit", "stderr"}


def _stamp_transforms(obj) -> None:
    """Give every stored ``Parameter`` the ``transform`` key a 0.45 log wrote."""
    if isinstance(obj, dict):
        if set(obj) == _PARAMETER_KEYS:
            obj["transform"] = "identity"
        for value in obj.values():
            _stamp_transforms(value)
    elif isinstance(obj, list):
        for value in obj:
            _stamp_transforms(value)


def test_a_log_written_with_transforms_opens_unchanged_in_meaning(
        tmp_path, pattern_file):
    """WP-1938 task 2: a history written at schema 0.45, when every stored
    ``Parameter`` carried ``transform``, opens with each word folded into the
    box the table already built from it.  No value moves, no repair note
    fires, and every other parameter reads exactly as it was written."""
    project = _create(tmp_path / "s.rex", pattern_file)
    want = project.refinement.structure.phases[0].model_dump()

    def edit(state):
        _stamp_transforms(state)
        phase = state["structure"]["phases"][0]
        phase["scale"].update(transform="softplus", min=0.0)
        phase["atoms"][0]["occ"].update(transform="logit", min=-1.0, max=2.0)
        phase["cell"]["a"].update(transform="exp")

    log = _age_log(project, "0.45", edit)
    text = log.read_text(encoding="utf-8")
    assert all(f'"transform": "{k}"' in text
               for k in ("softplus", "logit", "exp", "identity"))

    reopened = rx.Project.open(project.path)
    assert reopened.history_diagnostics == []
    got = reopened.refinement.structure.phases[0]
    assert (got.scale.min, got.scale.max) == (0.0, math.inf)
    assert (got.atoms[0].occ.min, got.atoms[0].occ.max) == (0.0, 1.0)
    assert got.cell.a.min == max(want["cell"]["a"]["min"], 0.0)
    want["atoms"][0]["occ"].update(min=0.0, max=1.0)
    want["cell"]["a"]["min"] = max(want["cell"]["a"]["min"], 0.0)
    assert got.model_dump() == want      # every value, and every other bound
    rows = {r.path: r for r in reopened.refinement.parameters()}
    assert (rows["phases.0.atoms.La.occ"].lo, rows["phases.0.atoms.La.occ"].hi) == (0.0, 1.0)


def _settings(obj) -> list:
    """Every refine setting a stored or dumped model holds."""
    if isinstance(obj, dict):
        return ([v for k, v in obj.items() if k in ("vary", "rotation_vary")]
                + [s for v in obj.values() for s in _settings(v)])
    if isinstance(obj, list):
        return [s for v in obj for s in _settings(v)]
    return []


def test_a_log_written_before_the_setting_reads_its_flags_as_left_to_the_plan(
        tmp_path, pattern_file):
    """WP-2341 A4 (D3, ruled 2026-12-07): before schema 0.64 every model wrote
    ``vary`` on every parameter and no ``fit()`` read it.  A log of that age
    opens with every flag ``None``, left to the plan, and fits to the same
    answer as a project that never stated one."""
    reference = _create(tmp_path / "ref.rex", pattern_file)
    want = reference.fit(plan=SHORT)
    project = _create(tmp_path / "s.rex", pattern_file)

    def edit(state):
        for key in ("structure", "instrument"):
            state[key].pop("schema_version", None)

        def stamp(obj, flag=[True]):  # alternate True and False, as old files mixed them
            if isinstance(obj, dict):
                if set(obj) == _PARAMETER_KEYS:
                    obj["vary"] = flag[0] = not flag[0]
                for value in obj.values():
                    stamp(value)
            elif isinstance(obj, list):
                for value in obj:
                    stamp(value)
        stamp(state["structure"])
        stamp(state["instrument"])

    log = _age_log(project, "0.62", edit)
    assert '"vary": true' in log.read_text(encoding="utf-8")
    reopened = rx.Project.open(project.path)
    ref = reopened.refinement
    assert set(_settings(ref.structure.model_dump())) == {None}
    assert set(_settings(ref.instrument.model_dump())) == {None}
    got = reopened.fit(plan=SHORT)
    assert ({p.path: p.value for p in got.parameters}
            == {p.path: p.value for p in want.parameters})


def test_a_unit_declared_later_is_no_range_to_restore(tmp_path, pattern_file):
    """WP-1451 declared extinction's unit, µm², after ``Phase`` inherited at
    0.35.  A log written before both holds that parameter's declared range and
    no unit: nothing is unbounded, so nothing is restored and no note blames
    issue #204 for a label no release before it could write."""
    def unitless_extinction(state):
        # every log before WP-1944 stored extinction; this tree writes None
        state["structure"]["phases"][0]["extinction"] = {
            "value": 0.0, "vary": False, "min": 0.0, "max": "Infinity",
            "expr": None, "unit": None, "stderr": None}
    project = _create(tmp_path / "s.rex", pattern_file)
    _age_log(project, "0.34", unitless_extinction)
    reopened = rx.Project.open(project.path)
    ext = reopened.refinement.structure.phases[0].extinction
    assert (ext.min, ext.unit) == (0.0, None)
    assert reopened.history_diagnostics == []


def test_a_log_that_never_stamped_its_schema_reads_as_the_oldest(
        tmp_path, pattern_file):
    project = _create(tmp_path / "s.rex", pattern_file)
    _age_log(project, None, _bare_occ())
    notes: list = []
    rx.RefinementTree.load(project.path / project.doc.history_file, diagnostics=notes)
    assert [n.code for n in notes] == ["DECLARED_RANGE_RESTORED"]


def test_each_class_is_repaired_from_its_own_version(tmp_path, pattern_file):
    """``Phase`` inherited at 0.35, ``Atom`` at 0.17.  A log written at 0.34
    with both left bare holds one defect and one choice: the scale gets its
    floor back, the biso is left as it was declared."""
    project = _create(tmp_path / "s.rex", pattern_file)

    def edit(state):
        _bare_biso()(state)
        state["structure"]["phases"][0]["scale"].update(_BARE)

    _age_log(project, "0.34", edit)
    reopened = rx.Project.open(project.path)
    phase = reopened.refinement.structure.phases[0]
    assert phase.scale.min == 0.0
    assert phase.atoms[1].biso.min == float("-inf")
    [note] = reopened.history_diagnostics
    assert note.where == ["phases.0.scale"] and "schema 0.35" in note.message


def test_a_stored_value_outside_the_declared_range_is_left_and_reported(
        tmp_path, pattern_file):
    """No value ever moves, and no record is refused: a range restored under a
    value it does not hold would refuse the log, and the declared box is not
    physics for every instrument (a coarse neutron line's Caglioti ``u`` sits
    far outside the X-ray one).  So the parameter is left as stored, still
    unbounded, and the note says so, naming the node and the value."""
    project = _create(tmp_path / "s.rex", pattern_file)
    # below the floor of 0 (an occupancy has had no ceiling since WP-2002)
    _age_log(project, "0.16", _bare_occ(-2.0))
    reopened = rx.Project.open(project.path)
    occ = reopened.refinement.structure.phases[0].atoms[1].occ
    assert (occ.value, occ.min, occ.max) == (-2.0, float("-inf"), float("inf"))
    [note] = reopened.history_diagnostics
    assert (note.code, note.level, note.where, note.value) == (
        "DECLARED_RANGE_NOT_RESTORED", "warning", ["phases.0.atoms.B.occ"], -2.0)
    assert "-2.0 in n0000" in note.message and "[0.0, inf]" in note.message


def test_a_parameter_is_restored_in_every_node_or_in_none(tmp_path, pattern_file):
    """One node inside the declared range and one outside it: restoring the
    first alone would hand a checkout of it a range the other refutes, so
    neither is restored and the note counts both."""
    project = _create(tmp_path / "s.rex", pattern_file)
    project.refinement.set_values({"phases.0.atoms.B.occ": 0.7})
    values = iter([0.5, -3.0])

    def edit(state):
        _bare_occ(next(values))(state)

    _age_log(project, "0.16", edit)
    notes: list = []
    tree = rx.RefinementTree.load(project.path / project.doc.history_file,
                                  diagnostics=notes)
    for node in tree.nodes.values():
        assert node.state.structure.phases[0].atoms[1].occ.min == float("-inf")
    [note] = notes
    assert note.code == "DECLARED_RANGE_NOT_RESTORED"
    assert "this history (2: n0000, n0001)" in note.message and "-3.0 in n0001" in note.message


def test_a_node_this_release_appends_to_an_old_log_is_read_at_its_own_version(
        tmp_path, pattern_file):
    """The header stamps a log's creation, and a log outlives the release that
    began it.  A node appended now carries its own stamp, so an explicit
    unbounded occupancy chosen today is a choice tomorrow, while the old node
    beside it is still repaired."""
    project = _create(tmp_path / "s.rex", pattern_file)
    _age_log(project, "0.16", _bare_occ())
    reopened = rx.Project.open(project.path)
    reopened.refinement.structure.phases[0].atoms[1].occ = Parameter(
        value=0.6, min=float("-inf"), max=float("inf"), unit=None,
        transform="identity")
    reopened.refinement.set_values({"phases.0.atoms.B.occ": 0.6})

    again = rx.Project.open(project.path)
    old, new = (again.history.nodes[n] for n in again.history.order)
    assert new.schema_version == rx.schemas.common.SCHEMA_VERSION
    assert old.schema_version is None
    # the declared range is [0, inf) since WP-2002, so the floor is what tells
    # the repaired node from the chosen one
    assert old.state.structure.phases[0].atoms[1].occ.min == 0.0
    assert new.state.structure.phases[0].atoms[1].occ.min == float("-inf")
    [note] = again.history_diagnostics
    assert "this history (n0000)" in note.message


def test_an_instrument_profile_is_the_other_read_point(tmp_path):
    """A saved profile carries an instrument too, so it is repaired by the
    same rule, gated on the stamp the writer now adds, restored or left per
    parameter.  A profile this release writes loads with nothing to say."""
    ins = rx.Instrument.debye_scherrer(wavelength=0.4139)
    path = tmp_path / "cal.json"
    rx.save_instrument_profile(ins, path)
    notes: list = []
    rx.load_instrument_profile(path, diagnostics=notes)
    assert notes == []

    doc = json.loads(path.read_text(encoding="utf-8"))
    doc.pop("schema_version")
    # V, whose declared box is the 2θ axis's mirror pair since WP-2002
    # (2026-10-23); zero_shift's box went (2026-10-20) and U, V and Y lost
    # their chosen floors, so the X left unrestored is one under its floor
    doc["instrument"]["profile"]["v"].update(_BARE)
    doc["instrument"]["profile"]["x"].update({**_BARE, "value": -0.1})
    path.write_text(json.dumps(doc), encoding="utf-8")
    loaded = rx.load_instrument_profile(path, diagnostics=notes)
    assert (loaded.profile.v.min, loaded.profile.v.max, loaded.profile.v.unit) == (
        -180.0 ** 2, 180.0 ** 2, "deg^2")
    assert loaded.profile.x.min == -float("inf") and loaded.profile.x.value == -0.1
    by_code = {n.code: n for n in notes}
    assert by_code["DECLARED_RANGE_RESTORED"].where == ["instrument.profile.v"]
    left = by_code["DECLARED_RANGE_NOT_RESTORED"]
    assert (left.where, left.value) == (["instrument.profile.x"], -0.1)
    assert "the profile cal.json" in left.message


def test_every_declared_range_read_point_exists_and_repairs():
    """``DECLARED_RANGE_READ_POINTS`` is a claim, checked the way
    ``READ_POINTS`` is (WP-1076): each names a reader that exists and that
    calls the one repair, so a moved reader cannot leave the tuple describing
    a reader that is gone or one that stopped repairing."""
    import importlib
    import inspect

    from rietx.schemas.migrate import DECLARED_RANGE_READ_POINTS

    assert len(DECLARED_RANGE_READ_POINTS) >= 2
    for dotted in DECLARED_RANGE_READ_POINTS:
        parts = dotted.split(".")
        for i in range(len(parts), 1, -1):
            try:
                target = importlib.import_module(".".join(parts[:i]))
            except ModuleNotFoundError:
                continue
            break
        for part in parts[i:]:
            target = getattr(target, part)
        assert "restore_declared_ranges(" in inspect.getsource(target), dotted


def test_a_future_format_version_is_refused_by_name(tmp_path, pattern_file):
    project = _create(tmp_path / "s.rex", pattern_file)
    doc_path = project.path / PROJECT_JSON
    raw = json.loads(doc_path.read_text(encoding="utf-8"))
    raw["format_version"] = "2"
    doc_path.write_text(json.dumps(raw), encoding="utf-8")
    with pytest.raises(ValueError, match="another version of rietx"):
        rx.Project.open(project.path)


def test_a_project_written_before_the_bump_still_opens(tmp_path, pattern_file):
    """The compatibility direction: old files must always open (WP-1207).

    The 1.2 → 1.3 bump added no key — what grew is the set of legal documents,
    since a project may now hold no phase. So a 1.2 document is a 1.3 document
    that happens to have one, and it must open unchanged rather than be
    migrated: the major gate is what refuses, and it still opens every 1.x.
    """
    project = _create(tmp_path / "s.rex", pattern_file)
    doc_path = project.path / PROJECT_JSON
    raw = json.loads(doc_path.read_text(encoding="utf-8"))
    raw["format_version"] = "1.2"
    doc_path.write_text(json.dumps(raw), encoding="utf-8")

    reopened = rx.Project.open(project.path)
    # read into the document as it is now, and the file left as it was (WP-2140)
    assert reopened.doc.format_version == PROJECT_FORMAT_VERSION
    assert json.loads(doc_path.read_text(encoding="utf-8")) == raw
    assert len(reopened.refinement.structure.phases) == 1
    # …and 1.0, the version every earlier project carries
    raw["format_version"] = "1.0"
    doc_path.write_text(json.dumps(raw), encoding="utf-8")
    assert len(rx.Project.open(project.path).refinement.structure.phases) == 1
    assert json.loads(doc_path.read_text(encoding="utf-8")) == raw


def test_a_pattern_only_project_is_created_saved_and_reopened(tmp_path, pattern_file):
    """``structure=None`` is a project, not an unfinished one (WP-1207).

    It round-trips through the directory like any other, its parameter table
    holds the instrument and the background, and the refusal is on the verb:
    ``fit`` raises before a stage compiles, while ``predict`` — which refines
    nothing — still answers.
    """
    project = rx.Project.create(tmp_path / "unknown.rex", pattern=pattern_file,
                                instrument=perturbed_models()[1])
    assert project.refinement.structure.phases == []
    project.save()

    reopened = rx.Project.open(project.path)
    assert reopened.refinement.structure.phases == []
    paths = [row.path for row in reopened.refinement.parameters()]
    assert paths and all(p.startswith("instrument.") for p in paths)
    assert not any(p.startswith("phases.") for p in paths)

    with pytest.raises(rx.NoPhasesError, match="needs at least one phase") as exc:
        reopened.fit()
    assert exc.value.code == "NO_PHASES"
    # evaluating the background as it stands is not a refinement
    assert len(reopened.refinement.predict(reopened.data)) == len(reopened.data.two_theta)


def test_multi_pattern_projects_are_refused_not_truncated(tmp_path, pattern_file):
    """The ``patterns`` list is the joint seam, not a feature yet."""
    project = _create(tmp_path / "s.rex", pattern_file)
    doc_path = project.path / PROJECT_JSON
    raw = json.loads(doc_path.read_text(encoding="utf-8"))
    raw["patterns"].append(dict(raw["patterns"][0]))
    doc_path.write_text(json.dumps(raw), encoding="utf-8")
    with pytest.raises(ValueError, match="single-pattern projects only"):
        rx.Project.open(project.path)


# ------------------------------------------------------- the reader *call*
def test_the_pdcif_block_is_recorded_and_replayed(tmp_path):
    """Re-opening must reproduce the reader call, not merely the file.

    The NIST SRM 660c certification file carries both a measured and a
    calculated block with identical tags, and the default read takes the first
    that parses — so a project that recorded only the path would come back with
    a different pattern, and (because the fingerprint would then disagree) as a
    hard error rather than a wrong answer.  Recording ``block`` is what makes it
    open at all.
    """
    cif = DATA / "nist_srm660c_100a.cif"
    structure, ins = perturbed_models()
    project = rx.Project.create(tmp_path / "cert.rex", pattern=cif,
                                structure=structure, instrument=ins,
                                reader_options={"block": "_calc"})

    assert project.data_ref.reader == "pdcif"
    assert project.data_ref.options == {"block": "_calc"}
    assert "calc" in project.data.metadata["block"]

    reopened = rx.Project.open(project.path)
    assert reopened.data.metadata["block"] == project.data.metadata["block"]
    # …and the default read really does pick a different block, so this matters
    assert rx.read_pattern(cif).metadata["block"] != project.data.metadata["block"]


# --------------------------------------------------------------- the session
def test_settings_drive_the_convenience_verbs(tmp_path, pattern_file):
    """``project.fit()`` runs under the project's own mode and limits, and
    its stored plan where the call passes it."""
    one = rx.RefinementPlan(stages=[
        rx.Stage("scale_bkg", ["phases.*.scale", "instrument.background.*"],
                 max_iter=5)])
    project = _create(tmp_path / "s.rex", pattern_file, plan=one,
                      two_theta_limits=(4.0, 20.0))
    result = project.fit(plan=project.doc.plan or 'mccusker_default')

    assert [s.name for s in result.stages] == ["scale_bkg"]   # no closing stage (WP-2222)
    assert project.refinement._limits == (4.0, 20.0)


def test_run_stage_uses_the_documents_mode_before_any_fit(tmp_path, pattern_file):
    """A Le Bail project driven one stage at a time must not start in Rietveld.

    ``Refinement.run_stage`` defaults ``mode`` to the value it carries, which
    before the first run is the ``"rietveld"`` default — so the mode a project
    selected has to be passed explicitly, and this is the test that says so.
    """
    project = _create(tmp_path / "s.rex", pattern_file, mode="lebail")
    result = project.run_stage(
        rx.Stage("scale_bkg", ["phases.*.scale", "instrument.background.*"],
                 max_iter=5))
    assert result.mode == "lebail"
    assert project.history[project.history.head].state.mode == "lebail"


def test_run_stage_takes_the_stored_plans_hold_threshold(tmp_path, pattern_file,
                                                        monkeypatch):
    """A stage driven by hand (the GUI's stage verb) reads the threshold the
    project's plan stores, or a hold the caller switched off comes back at the
    default for every stage run one at a time (WP-2002, B1).  A caller's own
    keyword still wins."""
    project = _create(tmp_path / "s.rex", pattern_file, plan="mccusker_default")
    seen = []
    monkeypatch.setattr(project.refinement, "run_stage",
                        lambda data, stage, **kw: seen.append(kw))
    stage = rx.Stage("scale_bkg", ["phases.*.scale"])

    project.run_stage(stage)
    assert seen[-1]["phase_support_sigma"] == 3.0
    project.doc.plan = project.doc.plan.model_copy(update={"phase_support_sigma": None})
    project.run_stage(stage)
    assert seen[-1]["phase_support_sigma"] is None
    project.run_stage(stage, phase_support_sigma=5.0)
    assert seen[-1]["phase_support_sigma"] == 5.0
    # and the correlation guard, the plan's other setting a stage reads
    assert seen[-1]["correlation_guard"] == 0.98
    project.doc.plan = project.doc.plan.model_copy(update={"correlation_guard": 0.9})
    project.run_stage(stage)
    assert seen[-1]["correlation_guard"] == 0.9


def test_set_excluded_regions_updates_document_and_data(tmp_path, pattern_file):
    project = _create(tmp_path / "s.rex", pattern_file)
    project.set_excluded_regions([(6.0, 6.5)])
    assert project.doc.excluded_regions == [(6.0, 6.5)]
    assert project.data.excluded_regions == [(6.0, 6.5)]
    project.save()
    assert rx.Project.open(project.path).data.excluded_regions == [(6.0, 6.5)]


def test_a_pattern_and_a_fit_refuse_an_inverted_interval_as_the_document_does():
    """WP-1986: `PatternData` took `(31, 30)` and masked nothing, and an
    inverted `two_theta_limits` failed as "fewer than 10 points remain"."""
    from pydantic import ValidationError

    tt = [10.0 + 0.1 * i for i in range(40)]
    data = rx.PatternData(two_theta=tt, intensity=[100.0] * 40)
    with pytest.raises(ValidationError, match=r"\(11\.0, 10\.5\) is inverted"):
        data.excluded_regions = [(11.0, 10.5)]
    with pytest.raises(ValidationError, match=r"\(11\.0, 11\.0\) is empty"):
        rx.PatternData(two_theta=tt, intensity=[100.0] * 40,
                       excluded_regions=[(11.0, 11.0)])
    # a list mutated in place reaches no validator, so the mask asks again
    data.excluded_regions.append((11.0, 10.5))
    with pytest.raises(ValueError, match=r"\(11\.0, 10\.5\) is inverted"):
        data.in_range_mask()
    data.excluded_regions.clear()
    with pytest.raises(ValueError, match=r"\(13\.0, 11\.0\) is inverted"):
        fitted_mask(data, (13.0, 11.0))

    from rietx.model.forward import compile_model
    structure, instrument = perturbed_models()
    with pytest.raises(ValueError, match=r"two_theta_limits must run low to "
                                         r"high: \(13\.0, 11\.0\) is inverted"):
        compile_model(structure, instrument, data, two_theta_limits=(13.0, 11.0))


def test_an_unrun_edit_is_in_the_log_before_any_save(tmp_path, pattern_file):
    """Nothing has to be saved for work to be durable.

    The tree exists from ``create``, so ``set_vary``/``set_values`` commit a node
    immediately — which is what settles the WP-1004 question of whether a project
    edited without running anything has state no history node describes.
    """
    project = _create(tmp_path / "s.rex", pattern_file)
    project.refinement.set_vary("instrument.zero_shift", True)
    project.refinement.set_values({"phases.0.cell.a": 4.16})

    reopened = rx.Project.open(project.path)  # no save() in between
    assert [n.action.kind for n in reopened.history.nodes.values()] == \
           ["root", "set_vary", "set_value"]
    assert reopened.refinement.fitted_structure.phases[0].cell.a.value == 4.16
    # the setting rides on the model in the node (WP-2341)
    row = {r.path: r for r in reopened.refinement.parameters()}["instrument.zero_shift"]
    assert row.vary is True and row.free


def test_reopen_mid_history_resumes_at_head(fitted_project, pattern):
    project, result = fitted_project
    assert result.node_id == project.history.head

    reopened = rx.Project.open(project.path)
    assert len(reopened.history) == 1 + len(SHORT.run_stages())
    assert reopened.refinement._head_id == project.history.head
    # the working state is the fitted one, not the as-created one
    fitted_a = project.refinement.fitted_structure.phases[0].cell.a.value
    assert reopened.refinement.fitted_structure.phases[0].cell.a.value == fitted_a
    assert reopened.refinement._free_paths == project.refinement._free_paths
    # and it can be continued: a new stage lands as a child of the head
    reopened.run_stage(rx.Stage("zero", ["instrument.zero_shift"], max_iter=5))
    assert reopened.history[reopened.history.head].parents == [result.node_id]


def test_a_reopened_project_can_replay_its_head(fitted_project):
    """The reopened tree and the reopened data are compatible in both directions.

    ``replay`` is the strictest check available: it refuses a pattern whose
    fingerprint does not match the tree, then recompiles the node's state from
    scratch.  Agreement with the node's cached metrics is close but not exact —
    those are *as-optimised*, measured on a model frozen at the values the stage
    started from (see ``NodeMetrics``).
    """
    project, _ = fitted_project
    reopened = rx.Project.open(project.path)

    replayed = rx.replay(reopened.history, "head", reopened.data)
    cached = reopened.history[reopened.history.head].metrics.statistics.rwp
    assert replayed.statistics.rwp == pytest.approx(cached, rel=1e-3)
    assert len(reopened.refinement.parameters()) == \
           len(project.refinement.parameters())


def test_a_project_reopens_on_the_scan_it_was_created_from(tmp_path):
    """The reader *call* is part of the reference, not just the bytes.

    A multi-scan file's sha256 and its parsed-array fingerprint say nothing
    about *which* scan was read, so ``scan`` has to be recorded beside ``block``
    — and recorded as the **effective** option, which is what re-opening
    replays.
    """
    structure, ins = perturbed_models()
    proj = rx.Project.create(tmp_path / "high.rex",
                             pattern=DATA / "rigaku_multiscan.ras",
                             structure=structure, instrument=ins,
                             reader_options={"scan": 1})

    ref = proj.doc.patterns[0]
    assert ref.reader == "ras"
    assert ref.options == {"scan": "1"}                # dict[str, str] on disk
    assert proj.data.two_theta == [20.0, 20.5, 21.0]

    reopened = rx.Project.open(tmp_path / "high.rex")
    assert reopened.data.two_theta == [20.0, 20.5, 21.0]
    assert reopened.doc.patterns[0].fingerprint == ref.fingerprint


def test_a_project_recorded_before_the_scan_refusal_still_opens(tmp_path):
    """Before WP-2006 a multi-scan file read with no ``scan=`` gave scan 0 and
    the project recorded no scan.  The reader now refuses that read, so the
    reopen names scan 0 itself, the recorded fingerprint vouches for it, and
    the choice joins the reference as the bank's does."""
    import json

    structure, ins = perturbed_models()
    rx.Project.create(tmp_path / "low.rex", pattern=DATA / "rigaku_multiscan.ras",
                      structure=structure, instrument=ins,
                      reader_options={"scan": 0})
    doc_path = tmp_path / "low.rex" / "project.json"
    doc = json.loads(doc_path.read_text(encoding="utf-8"))
    doc["patterns"][0]["options"] = {}          # what an old project holds
    doc_path.write_text(json.dumps(doc), encoding="utf-8")

    reopened = rx.Project.open(tmp_path / "low.rex")
    assert reopened.data.two_theta == [10.0, 10.5, 11.0]
    assert reopened.doc.patterns[0].options == {"scan": "0"}


@pytest.mark.parametrize("mode, expected", [
    ("rietveld", "mccusker_default"),
    ("lebail", "profile_only"),
    ("pawley", "pawley_default"),
])
def test_a_preset_name_is_stored_through_the_projects_mode(tmp_path, pattern_file,
                                                           mode, expected):
    """``Project.create`` records the plan that will run (WP-2102), expanded
    by ``resolve_plan`` as ``Refinement.fit`` and the GUI's preset route
    expand it.  Looked up by hand, a Le Bail project created with the default
    name stored and ran a scale stage the mode force-fixes."""
    from rietx.schemas.plan import PlanSpec
    from rietx.strategy.staged import PLAN_PRESETS

    project = _create(tmp_path / f"{mode}.rex", pattern_file, mode=mode,
                      plan="mccusker_default")
    # compared as specs: ``pawley_default`` has ``profile_only``'s stages, so
    # ``preset_name`` names the first of the two
    want = PlanSpec.from_plan(PLAN_PRESETS[expected]())
    assert project.doc.plan == want
    assert rx.Project.open(project.path).doc.plan == want


@pytest.mark.parametrize("name", ["mccusker_default", "magnetic_width"])
def test_a_project_one_1_13_wrote_keeps_the_null_it_stored(tmp_path, pattern_file, name):
    """#1854, Yue's ruling of 2026-12-08 ("Accept both"): a project may store
    ``"auto"``, and one 1.13 wrote keeps the ``null`` it stored.  Opening it
    rewrites nothing and does not read the ``null`` as ``"auto"``, whatever
    the preset or the stamp, so a ``magnetic_width`` project of 1.13 opens
    with the ``None`` it was saved with."""
    project = _create(tmp_path / "p.rex", pattern_file, plan=name)
    assert project.doc.plan.closing_window_tol == "auto"
    doc_path = project.path / PROJECT_JSON
    for version in ("1.13.0", "1.13.2", "1.14.0.dev0+g51699b58e0da", "1.14.0"):
        doc = json.loads(doc_path.read_text(encoding="utf-8"))
        doc["package_version"] = version
        doc["plan"]["closing_window_tol"] = None
        doc_path.write_text(json.dumps(doc), encoding="utf-8")
        before = doc_path.read_text(encoding="utf-8")
        plan = rx.Project.open(project.path).doc.plan
        assert plan.closing_window_tol is None, version
        assert json.loads(doc_path.read_text(encoding="utf-8"))["plan"][
            "closing_window_tol"] is None and doc_path.read_text(encoding="utf-8") == before
    # and a stored "auto" opens as itself
    doc = json.loads(doc_path.read_text(encoding="utf-8"))
    doc["plan"]["closing_window_tol"] = "auto"
    doc_path.write_text(json.dumps(doc), encoding="utf-8")
    assert rx.Project.open(project.path).doc.plan.closing_window_tol == "auto"


@pytest.mark.parametrize("name", ["mccusker_default", "mccusker_structural", "sample_refine",
                                  "magnetic_width"])
def test_a_preset_1_14_0_stored_keeps_its_name(tmp_path, pattern_file, name):
    """1.14.0 stored ``null`` where a preset now stores ``"auto"``, and 1 Le Bail
    pass where it now stores 10.  The two run
    alike under every preset with no stage for a magnetic width, so the project
    is still shown under the preset's name, and its plan still follows a change
    of fit mode.  Under ``magnetic_width`` they differ, so there it is a plan of
    its own."""
    from rietx.gui.method import follow_plan
    from rietx.schemas.plan import PlanSpec
    from rietx.strategy.staged import resolve_plan

    project = _create(tmp_path / "p.rex", pattern_file, plan=name)
    kind = project.refinement.instrument.geometry.kind
    spec = project.doc.plan.model_copy(
        update={"closing_window_tol": None, "lebail_passes": 1})
    if name == "magnetic_width":
        assert spec.preset_name("rietveld", kind) is None
        return
    assert spec.preset_name("rietveld", kind) == name
    # under Le Bail the two caps differ, so there the stored plan is its own
    assert spec.preset_name("lebail", kind) is None
    edited = spec.model_copy(update={"correlation_guard": 0.5})
    assert edited.preset_name("rietveld", kind) is None
    project.doc.plan = spec
    assert follow_plan(project.doc, "rietveld", "pawley", geometry_was=kind, geometry=kind)
    assert project.doc.plan == PlanSpec.from_plan(resolve_plan("mccusker_default", "pawley", kind))


@pytest.mark.parametrize("name", sorted(rx.PLAN_PRESETS))
def test_a_preset_stored_before_q_keeps_its_name(tmp_path, pattern_file, name):
    """A preset's cell stage frees a modulation vector's components too (WP-2420), and a
    project saved before that holds the stage without them.  They match nothing on a
    phase with no modulation, so the plan is still the preset, and still follows a
    change of fit mode: left as Pawley's, it fitted a Rietveld phase with no scale."""
    from rietx.gui.method import PLAN_KEY, follow_plan
    from rietx.schemas.plan import PlanSpec
    from rietx.strategy.staged import PLAN_INFO, resolve_plan

    now = PlanSpec.from_plan(rx.PLAN_PRESETS[name]())
    # as stored: the glob spelled here, so that this does not follow the code
    q = "phases.*.modulation.vectors.*.q*"
    then = now.model_copy(deep=True)
    for stage in then.stages:
        stage.turn_on = [g for g in stage.turn_on if g != q]
    assert then.preset_name() == now.preset_name() is not None
    if then == now:
        return
    # on a modulated phase it leaves q where it is, which the preset does not
    assert then.preset_name(modulated=True) is None
    assert now.preset_name(modulated=True) == now.preset_name()
    edited = then.model_copy(update={"correlation_guard": 0.5})
    assert edited.preset_name() is None
    if "pawley" not in PLAN_INFO[name].modes:
        return
    project = _create(tmp_path / "p.rex", pattern_file, plan="mccusker_default")
    kind = project.refinement.instrument.geometry.kind
    stored = PlanSpec.from_plan(resolve_plan(name, "pawley", kind))
    for stage in stored.stages:
        stage.turn_on = [g for g in stage.turn_on if g != q]
    project.doc.plan = stored
    assert follow_plan(project.doc, "pawley", "rietveld", geometry_was=kind, geometry=kind)
    assert any("phases.*.scale" in s.turn_on for s in project.doc.plan.stages)
    # beside a preset Pawley set aside, the stored plan still stands in for it
    if name == "pawley_default":
        project.doc.plan, project.doc.ui[PLAN_KEY] = stored, "sample_refine"
        assert follow_plan(project.doc, "pawley", "rietveld", geometry_was=kind, geometry=kind)
        assert project.doc.plan == PlanSpec.from_plan(
            resolve_plan("sample_refine", "rietveld", kind))


def test_a_stored_plan_holding_max_iter_0_still_opens(tmp_path, pattern_file):
    """Every old file opens (WP-1947, the review of #1640).

    ``max_iter=0`` was a legal stage budget until WP-1947: the GUI's field had
    no minimum and the agent skill taught ``run_stage(turn_on=[], max_iter=0)``
    for an evaluation.  A project whose ``project.json`` plan, or whose history
    header's plan, holds one must open as it did.  The refusal meets new input
    where it enters, so running the stored stage says what to call instead.
    """
    one = rx.RefinementPlan(stages=[rx.Stage("scale", ["phases.*.scale"],
                                             max_iter=5)])
    root = tmp_path / "old.rex"
    project = _create(root, pattern_file, plan=one)
    project.fit(plan=project.doc.plan or 'mccusker_default')
    project.save()
    stored = json.loads((project.path / PROJECT_JSON).read_text(encoding="utf-8"))
    stored["plan"]["stages"][0]["max_iter"] = 0
    (project.path / PROJECT_JSON).write_text(json.dumps(stored), encoding="utf-8")
    # the history header carries its own copy of the plan (a PlanSpec too)
    log = project.path / "history.jsonl"
    lines = log.read_text(encoding="utf-8").splitlines()
    first = json.loads(lines[0])
    assert first["record"] == "header"
    first["header"]["plan"] = stored["plan"]
    log.write_text("\n".join([json.dumps(first), *lines[1:]]) + "\n", encoding="utf-8")

    reopened = rx.Project.open(project.path)
    assert reopened.doc.plan.stages[0].max_iter == 0
    assert reopened.history.header.plan.stages[0].max_iter == 0
    # run, the stored stage is refused in rietx's words, before any fit
    with pytest.raises(ValueError, match=r"max_iter=0.*ref\.evaluate\(data\)"):
        reopened.fit(plan=reopened.doc.plan)


@pytest.mark.parametrize("name, value, how", [
    ("excluded_regions", [(20.0, 22.0)], r"set_excluded_regions\(regions\)"),
    ("two_theta_limits", (20.0, 60.0), r"project\.doc\.two_theta_limits ="),
    ("mode", "lebail", r"project\.doc\.mode ="),
    ("plan", "mccusker_structural", r"project\.doc\.plan =")])
def test_a_setting_assigned_to_the_project_is_refused_and_names_the_way(
        tmp_path, pattern_file, name, value, how):
    """It made an attribute nothing read, and the next fit ignored it (WP-2398)."""
    project = _create(tmp_path / "s.rex", pattern_file)
    before = project.doc.model_dump()
    with pytest.raises(AttributeError, match=how):
        setattr(project, name, value)
    assert project.doc.model_dump() == before and not hasattr(project, name)
