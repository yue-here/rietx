"""Refinement history DAG: recording, restore fidelity, branching, light mode."""

from __future__ import annotations

import copy
import io
import math
import re
from pathlib import Path

import pytest

import rietx as rx
from rietx.history.store import LogEnd
from rietx.params.vector import ParameterTable
from rietx.refine import replay
from rietx.schemas.instrument import BackgroundChebyshev
from tests.test_refine_synthetic import perturbed_models, synthesize

OUT = Path(__file__).parent / "output"

# A short plan: enough stages to branch from, fast enough for a unit test.
SHORT = rx.RefinementPlan(stages=[
    rx.Stage("scale_bkg", ["phases.*.scale", "instrument.background.*"], max_iter=40),
    rx.Stage("cell", ["phases.*.cell.*"], max_iter=40),
])


@pytest.fixture(scope="module")
def pattern():
    return synthesize()


@pytest.fixture(scope="module")
def fitted(pattern):
    """A completed Rietveld fit with history, reused across read-only tests."""
    structure, ins = perturbed_models()
    ref = rx.Refinement(structure, ins)
    result = ref.fit(pattern, plan=SHORT)
    return ref, result


# ---------------------------------------------------------------- recording
def test_records_a_node_per_stage(fitted):
    ref, result = fitted
    tree = ref.history
    # root + one node per stage the fit ran; no closing stage by default (WP-2222)
    assert len(tree) == 1 + len(SHORT.run_stages())
    assert tree.root.action.kind == "root"
    assert [n.action.name for n in tree.nodes.values() if n.action.kind == "stage"] \
        == ["scale_bkg", "cell"]
    assert result.node_id == tree.order[-1]
    assert result.tree_id == tree.header.tree_id
    # every fitted node carries its own agreement indices
    for node in tree.nodes.values():
        if node.action.kind == "stage":
            assert node.metrics.statistics is not None
            assert node.metrics.status in {"converged", "max_iter", "diverged"}


def test_action_records_the_equivalent_api_call(fitted):
    ref, _ = fitted
    node = ref.history[ref.history.order[-1]]
    call = node.action.api_call()
    assert "run_stage" in call and "cell" in call


def test_a_stage_call_carries_its_partition_settings(pattern):
    """A node's call runs the stage the node ran (WP-1947, from WP-1986).

    It dropped ``lebail_cycles`` and ``lebail_tol``, so a Le Bail stage run
    with its own budget rendered a call that ran the defaults.  A default
    stage's line is unchanged, and an old node's 3 and 0.0 now render too,
    since that is what it ran.
    """
    from rietx.schemas.history import NodeAction

    structure, ins = perturbed_models()
    ref = rx.Refinement(structure, ins)
    ref.fit(pattern, mode="lebail", telemetry=False, plan=rx.RefinementPlan(
        stages=[rx.Stage("cell", ["phases.*.cell.*"], lebail_cycles=40,
                         lebail_tol=1e-5)]))
    node = next(n for n in ref.history.nodes.values() if n.action.name == "cell")
    call = node.action.api_call()
    assert "lebail_cycles=40" in call and "lebail_tol=1e-05" in call
    # and the call runs it: evaluated against a stand-in that keeps the stage
    seen = []

    class _Ref:
        def run_stage(self, data, stage, **settings):
            seen.append(stage)

    eval(call, {"rx": rx, "ref": _Ref(), "data": None})
    assert (seen[0].lebail_cycles, seen[0].lebail_tol) == (40, 1e-5)

    default = NodeAction(kind="stage", name="s", turn_on=["a"],
                         lebail_cycles=rx.Stage("s", []).lebail_cycles,
                         lebail_tol=rx.Stage("s", []).lebail_tol)
    assert "lebail" not in default.api_call()
    assert "lebail_cycles=3, lebail_tol=0.0" in NodeAction(
        kind="stage", name="s").api_call()


# ---------------------------------------------------------- restore fidelity
def test_checkout_restores_every_parameter_exactly(pattern):
    """The load-bearing invariant: a checkpoint loses no state.

    Checked on the parameter values themselves, bit for bit — an Rwp
    comparison would be a lossy proxy for this.
    """
    structure, ins = perturbed_models()
    ref = rx.Refinement(structure, ins)
    ref.fit(pattern, plan=SHORT)
    tree = ref.history

    for node in tree.nodes.values():
        ref.checkout(node.id)
        table = ParameterTable(ref.fitted_structure, ref.fitted_instrument)
        recorded = ParameterTable(node.state.structure, node.state.instrument)
        assert {e.path: e.value for e in table.entries} \
            == {e.path: e.value for e in recorded.entries}
        # the free set is not stored on the models, so it rides alongside
        table.set_vary(["*"], False)
        for path in node.state.free_paths:
            table.set_vary([path], True)
        assert table.free_paths == node.state.free_paths


def test_replay_agrees_with_recorded_metrics(fitted, pattern):
    """Replay recompiles at the node's own values, so it can differ slightly
    from the as-optimised metrics (frozen at the values the stage started
    from).  The tolerance is wide enough for that refreeze and far too tight
    to survive any actual loss of state."""
    ref, _ = fitted
    tree = ref.history
    for node in tree.nodes.values():
        if node.metrics.statistics is None:
            continue
        again = replay(tree, node.id, pattern)
        assert again.statistics.rwp == pytest.approx(
            node.metrics.statistics.rwp, rel=1e-2)


def test_replay_is_deterministic(fitted, pattern):
    ref, _ = fitted
    a = replay(ref.history, ref.history.order[-1], pattern)
    b = replay(ref.history, ref.history.order[-1], pattern)
    assert a.statistics.rwp == b.statistics.rwp
    assert a.y_calc == b.y_calc


def test_a_node_whose_stage_moved_nothing_discrete_replays_exactly(fitted, pattern):
    """`scale_bkg` refines only scale and background, neither of which enters
    the frozen reflection list or windows, so its refreeze is a no-op.

    The bar is machine precision, not bit-equality: the replay round trip
    re-encodes the committed physical values through the transforms and
    re-evaluates, and whether that lands on the identical bits is libm luck,
    not state.  It held by luck until WP-1112's window re-sizing moved the
    converged values — bit-equal on darwin/arm64, 1 ulp apart on Linux
    x86-64 (CI, 2026-08-21).  What the pin exists to catch is *state loss*,
    which moves Rwp through the tolerance of the drift test above by orders
    of magnitude, never by ulps."""
    ref, _ = fitted
    node = [n for n in ref.history.nodes.values() if n.action.name == "scale_bkg"][0]
    again = replay(ref.history, node.id, pattern)
    assert again.statistics.rwp == pytest.approx(
        node.metrics.statistics.rwp, rel=1e-12)


# --------------------------------------------------------------- Le Bail
def test_lebail_restore_keeps_extracted_intensities(pattern):
    """Le Bail intensities live outside θ and are path-dependent, so a node
    that loses them cannot reproduce itself."""
    structure, ins = perturbed_models()
    ref = rx.Refinement(structure, ins)
    ref.fit(pattern, mode="lebail", plan=SHORT)
    tree = ref.history

    node = tree[tree.order[-1]]
    assert node.state.mode == "lebail"
    assert node.state.reflections, "no per-hkl state captured"
    assert len(node.state.reflections[0].intensity) == len(node.state.reflections[0].hkl)

    good = replay(tree, node.id, pattern)

    # Prove the stored intensities are load-bearing: strip them and the same
    # state fits far worse, because compile_model re-seeds them flat.
    stripped = copy.deepcopy(tree)
    stripped.nodes[node.id].state.reflections = []
    bad = replay(stripped, node.id, pattern)
    assert bad.statistics.rwp > good.statistics.rwp * 1.05, (
        f"clearing the hkl→I map barely changed Rwp "
        f"({good.statistics.rwp:.4f} → {bad.statistics.rwp:.4f}); "
        "the Le Bail restore path is not doing anything")


def test_replay_does_not_mutate_le_bail_state(pattern):
    """``lebail_update`` mutates intensities in place; merely inspecting a
    checkpoint must never call it."""
    structure, ins = perturbed_models()
    ref = rx.Refinement(structure, ins)
    ref.fit(pattern, mode="lebail", plan=SHORT)
    tree = ref.history
    node = tree[tree.head]

    before = list(node.state.reflections[0].intensity)
    first = replay(tree, node.id, pattern)
    second = replay(tree, node.id, pattern)
    after = list(node.state.reflections[0].intensity)

    assert before == after
    assert first.statistics.rwp == second.statistics.rwp


# --------------------------------------------------------------- branching
def test_branching_creates_independent_leaves(pattern):
    structure, ins = perturbed_models()
    ref = rx.Refinement(structure, ins)
    ref.fit(pattern, plan=SHORT)
    tree = ref.history

    mid = [n for n in tree.nodes.values() if n.action.name == "scale_bkg"][0]
    frozen = mid.model_dump_json()

    ref.checkout(mid.id)
    alt = ref.run_stage(pattern, rx.Stage("profile_w", ["instrument.profile.w"],
                                          max_iter=40))

    leaves = tree.leaves()
    assert len(leaves) == 2, [n.id for n in leaves]
    assert {n.action.name for n in leaves} == {"cell", "profile_w"}
    assert tree.children(mid.id).__len__() == 2
    # recording a sibling must not disturb the node it branched from
    assert mid.model_dump_json() == frozen
    assert alt.statistics.rwp > 0


def test_branch_gives_a_second_working_tree(pattern):
    structure, ins = perturbed_models()
    ref = rx.Refinement(structure, ins)
    ref.fit(pattern, plan=SHORT)
    tree = ref.history
    mid = [n for n in tree.nodes.values() if n.action.name == "scale_bkg"][0]

    other = ref.branch(mid.id)
    assert other.history is tree
    other.run_stage(pattern, rx.Stage("w", ["instrument.profile.w"], max_iter=30))
    assert len(tree.leaves()) == 2


def test_from_node_reopens_a_checkpoint(pattern):
    structure, ins = perturbed_models()
    ref = rx.Refinement(structure, ins)
    ref.fit(pattern, plan=SHORT)
    tree = ref.history
    reopened = rx.Refinement.from_node(tree, tree.root.id)
    assert reopened.history is tree
    assert reopened.fitted_structure.phases[0].cell.a.value == pytest.approx(
        tree.root.state.structure.phases[0].cell.a.value)


# -------------------------------------------------------------- light mode
def test_history_disabled_is_inert_and_identical(pattern):
    structure, ins = perturbed_models()
    on = rx.Refinement(structure, ins, history=True).fit(pattern, plan=SHORT)
    off_ref = rx.Refinement(structure, ins, history=False)
    off = off_ref.fit(pattern, plan=SHORT)

    assert off_ref.history is None
    assert off.node_id is None and off.tree_id is None
    # the light path must not perturb the numbers in any way
    assert off.statistics.rwp == on.statistics.rwp
    assert off.statistics.chi2 == on.statistics.chi2

    with pytest.raises(RuntimeError, match="no history"):
        off_ref.checkout("n0000")


def test_refine_function_defaults_to_no_history(pattern):
    structure, ins = perturbed_models()
    result = rx.refine(pattern, structure, ins, plan=SHORT)
    assert result.node_id is None


def test_edit_refuses_a_model_with_no_parameter_table(pattern):
    """WP-1035: ``edit`` is the one write pydantic cannot check.

    A ``Structure`` validates against its schema knowing no crystallography;
    every symmetry refusal in this package is raised where a ``ParameterTable``
    is *constructed*, and the snapshot ``edit`` commits never constructs one. So
    an incompatible model used to be accepted, recorded as a node, and then raise
    from whatever next asked for the table — leaving the working state somewhere
    no fit and no listing can be built from. Measured through the GUI as a 500 on
    the following ``GET /api/params``, but the exposure was the library's.
    """
    structure, ins = perturbed_models()
    ref = rx.Refinement(structure, ins)
    ref.fit(pattern, plan=SHORT)
    head, n_nodes = ref.history.head, len(ref.history)

    bad = copy.deepcopy(ref.structure)
    bad.phases[0].atoms[0].aniso = rx.AnisoU.isotropic(0.006, bad.phases[0].cell)
    bad.phases[0].atoms[0].aniso.u12.value = 0.004   # no cubic site allows shear
    with pytest.raises(ValueError, match="no parameter table"):
        ref.edit(structure=bad, label="should not land")

    # nothing moved: not the head, not the node count, not the working models
    assert (ref.history.head, len(ref.history)) == (head, n_nodes)
    assert ref.structure.phases[0].atoms[0].aniso is None
    assert ParameterTable(ref.structure, ref.instrument).entries

    # …and the gate reads the *proposed* pair, so an edit that repairs a broken
    # state is not refused by the damage it is undoing
    ref.structure.phases[0].atoms[0].aniso = bad.phases[0].atoms[0].aniso
    with pytest.raises(ValueError):
        ref.parameters()                              # the state of record
    fixed = copy.deepcopy(ref.structure)
    fixed.phases[0].atoms[0].aniso = None
    assert ref.edit(structure=fixed, label="repair") is not None
    assert ref.parameters()


# ------------------------------------------------------------- persistence
def test_jsonl_round_trip(tmp_path, pattern):
    structure, ins = perturbed_models()
    path = tmp_path / "run.jsonl"
    ref = rx.Refinement(structure, ins, history=str(path))
    ref.fit(pattern, plan=SHORT)
    ref.history.tag(ref.history.root.id, "start")

    loaded = rx.RefinementTree.load(path)
    assert loaded.order == ref.history.order
    for nid in ref.history.order:
        assert loaded.nodes[nid].model_dump_json() == ref.history.nodes[nid].model_dump_json()
    assert loaded.refs.get("start") == ref.history.root.id
    assert loaded.header.data_fingerprint == ref.history.header.data_fingerprint

    # ±inf parameter bounds must survive the state round-trip
    atom_x = loaded.root.state.structure.phases[0].atoms[0].x
    assert math.isinf(atom_x.max) and math.isinf(atom_x.min)


def test_a_reused_history_path_is_refused_and_the_log_keeps_one_tree(tmp_path, pattern):
    """A log holds one tree (WP-2031).

    Until then a second ``Refinement`` on the same path appended a second
    header and restarted the ids at ``n0000``, so ``load`` reported 4 nodes
    where its dict held 2 and the summary drew ``n0001`` twice.
    """
    path = tmp_path / "fit.jsonl"
    ref = rx.Refinement(*perturbed_models(), history=path)
    ref.fit(pattern, plan=SHORT)
    before = path.read_bytes()

    with pytest.raises(FileExistsError, match=re.escape(str(path))):
        rx.Refinement(*perturbed_models(), history=str(path))
    with pytest.raises(FileExistsError, match="Refinement.from_node"):
        rx.RefinementTree.for_data(pattern, path=path)
    assert path.read_bytes() == before                   # nothing appended

    loaded = rx.RefinementTree.load(path)
    assert len(loaded) == len(loaded.nodes) == len(ref.history)
    ids = re.findall(r"\bn\d{4}\b", loaded.summary())
    assert len(ids) == len(set(ids)) == len(loaded)

    # the documented way on: load, then open a refinement on the tree
    resumed = rx.Refinement.from_node(loaded, "head")
    resumed.run_stage(pattern, rx.Stage("zero", ["instrument.zero_shift"], max_iter=5))
    again = rx.RefinementTree.load(path)
    assert len(again) == len(again.nodes) == len(resumed.history) == len(ref.history) + 1


def test_an_empty_history_file_holds_no_tree(tmp_path, pattern):
    path = tmp_path / "empty.jsonl"
    path.write_text("\n", encoding="utf-8")
    ref = rx.Refinement(*perturbed_models(), history=path)
    ref.run_stage(pattern, rx.Stage("scale", ["phases.*.scale"], max_iter=5))
    assert len(rx.RefinementTree.load(path)) == len(ref.history) == 2


def test_a_log_written_with_two_trees_loads_the_last_and_names_the_skipped_lines(
        tmp_path, pattern):
    """A release before WP-2031 could write one; it must still open.

    Ruled by the maintainer 2026-11-03: the last tree loads, each earlier one
    is said as ``HISTORY_EARLIER_TREE_SKIPPED`` with its lines, and a node
    committed on the loaded tree reloads inside it.
    """
    first, second = tmp_path / "a.jsonl", tmp_path / "b.jsonl"
    rx.Refinement(*perturbed_models(), history=first).run_stage(
        pattern, rx.Stage("scale", ["phases.*.scale"], max_iter=5))
    ref = rx.Refinement(*perturbed_models(), history=second)
    for stage in ("scale", "zero"):
        ref.run_stage(pattern, rx.Stage(stage, ["phases.*.scale"], max_iter=5))
    n_first = len(first.read_text(encoding="utf-8").splitlines())
    doubled = tmp_path / "doubled.jsonl"
    doubled.write_text(first.read_text(encoding="utf-8") + second.read_text(encoding="utf-8"),
                       encoding="utf-8")
    before = doubled.read_bytes()

    notes: list = []
    tree = rx.RefinementTree.load(doubled, diagnostics=notes)
    alone = rx.RefinementTree.load(second)
    assert tree.order == alone.order and len(tree) == len(tree.nodes) == len(ref.history)
    assert tree.header == alone.header and tree.head == alone.head
    assert doubled.read_bytes() == before                # nothing rewritten

    (note,) = notes
    assert (note.code, note.level, note.value) == ("HISTORY_EARLIER_TREE_SKIPPED",
                                                   "warning", 2.0)
    assert f"lines 1-{n_first}" in note.message
    assert f"from line {n_first + 1}" in note.message
    assert f"lines 1-{n_first}" in note.suggestion

    # the skipped tree is still there to read, by the suggestion's recipe
    split = tmp_path / "split.jsonl"
    split.write_text("".join(doubled.read_text(encoding="utf-8")
                             .splitlines(keepends=True)[:n_first]), encoding="utf-8")
    assert rx.RefinementTree.load(split).order == rx.RefinementTree.load(first).order

    # a node committed on the loaded tree lands inside it on the next load
    rx.Refinement.from_node(tree, "head").run_stage(
        pattern, rx.Stage("zero", ["instrument.zero_shift"], max_iter=5))
    again: list = []
    reloaded = rx.RefinementTree.load(doubled, diagnostics=again)
    assert len(reloaded) == len(reloaded.nodes) == len(alone) + 1 == len(tree)
    assert [d.code for d in again] == ["HISTORY_EARLIER_TREE_SKIPPED"]


def _step(ref, k: int) -> None:
    """One edit by a program that does not see the other's lines, as every
    release before WP-2397 wrote: it numbers by its own tree and never asks
    whether the log grew."""
    ref.history._end = LogEnd()
    ref.set_values({"instrument.zero_shift": 0.001 * k})


def _shared_log(path, pattern):
    """A log of two steps, and two programs that each opened it there."""
    rx.Refinement(*perturbed_models(), history=path).run_stage(
        pattern, rx.Stage("scale", ["phases.*.scale"], max_iter=5))
    return [rx.Refinement.from_node(rx.RefinementTree.load(path), "head") for _ in range(2)]


def _zero(node) -> float:
    return node.state.instrument.zero_shift.value


def test_a_step_number_held_twice_loads_once_and_names_the_step_left_out(tmp_path, pattern):
    """WP-2407: the later line loads, the earlier is said, the file is not touched."""
    path = tmp_path / "fit.jsonl"
    a, b = _shared_log(path, pattern)
    _step(a, 1)
    _step(b, 2)
    before = path.read_text(encoding="utf-8")
    lines = before.splitlines(keepends=True)

    notes: list = []
    tree = rx.RefinementTree.load(path, diagnostics=notes)
    assert path.read_text(encoding="utf-8") == before
    assert tree.order == list(tree.nodes) == ["n0000", "n0001", "n0002"]
    assert _zero(tree["n0002"]) == pytest.approx(0.002) and tree.head == "n0002"
    (note,) = notes
    assert (note.code, note.level, note.value) == ("HISTORY_CLASHING_STEP_SKIPPED",
                                                   "warning", 1.0)
    n = len(lines)
    assert f"n0002 set_value (line {n - 1})" in note.message
    assert f"delete line {n} from the copy" in note.suggestion

    # the recipe reads the step left out, and that copy has nothing to say
    copied = tmp_path / "copy.jsonl"
    copied.write_text("".join(lines[:-1]), encoding="utf-8", newline="\n")
    said: list = []
    assert _zero(rx.RefinementTree.load(copied, diagnostics=said)["n0002"]) \
        == pytest.approx(0.001)
    assert said == []

    # a step added to the loaded tree takes a free number, and reloads
    rx.Refinement.from_node(tree, "head").set_values({"instrument.zero_shift": 0.003})
    again: list = []
    reloaded = rx.RefinementTree.load(path, diagnostics=again)
    assert reloaded.order == ["n0000", "n0001", "n0002", "n0003"]
    assert _zero(reloaded["head"]) == pytest.approx(0.003)
    assert [d.message for d in again] == [note.message]


def test_a_whole_branch_held_twice_loads_as_one_line_of_steps(tmp_path, pattern):
    """Each step stood twice under its parent, so every clash doubled the
    printed tree: 12 of them drew 8193 lines (WP-2407)."""
    path = tmp_path / "fit.jsonl"
    a, b = _shared_log(path, pattern)
    for k in range(4):
        _step(a, k)
        _step(b, 10 + k)
    _step(a, 4)                              # a number only one program reached
    a.history.tag("n0005", "mine")

    notes: list = []
    tree = rx.RefinementTree.load(path, diagnostics=notes)
    ids = [f"n{k:04d}" for k in range(7)]
    assert tree.order == list(tree.nodes) == ids
    assert [n.id for n in tree.lineage("head")] == ids
    assert len(tree.summary().splitlines()) == 1 + len(tree)
    assert [round(_zero(tree[i]) * 1000) for i in ids[2:]] == [10, 11, 12, 13, 4]
    assert tree["mine"].id == "n0005"
    (note,) = notes
    assert note.value == 4.0
    assert [i for i in ids if i in note.message] == ids[2:6]
    first = len(path.read_text(encoding="utf-8").splitlines()) - 9
    assert f"delete lines {first + 1}, {first + 3}, {first + 5}, {first + 7} from" \
        in note.suggestion


def test_the_recipe_reads_every_step_left_out_when_one_program_overtakes(tmp_path, pattern):
    """The copy holds each left-out step with its own values.  It can still
    mix the programs, which the help entry says (WP-2407)."""
    path = tmp_path / "fit.jsonl"
    a, b = _shared_log(path, pattern)
    for ref, k in [(a, 2), (a, 3), (a, 4), (b, 12), (b, 13), (b, 14), (b, 15), (a, 5), (a, 6)]:
        _step(ref, k)

    def held(where, notes):
        tree = rx.RefinementTree.load(where, diagnostics=notes)
        return [round(_zero(tree[i]) * 1000) for i in tree.order[2:]]

    notes: list = []
    assert held(path, notes) == [12, 13, 14, 5, 6]
    lines = path.read_text(encoding="utf-8").splitlines(keepends=True)
    named = re.search(r"delete lines ([\d, -]+) from", notes[0].suggestion)[1]
    drop = {n for part in named.split(", ")
            for lo, _, hi in [part.partition("-")] for n in range(int(lo), int(hi or lo) + 1)}
    copied = tmp_path / "copy.jsonl"
    copied.write_text("".join(row for n, row in enumerate(lines, 1) if n not in drop),
                      encoding="utf-8", newline="\n")
    said: list = []
    assert held(copied, said) == [2, 3, 4, 15, 6] and said == []


def test_a_line_written_twice_alike_loses_nothing(tmp_path, pattern):
    """``save`` wrote a loaded clash's kept step twice, and a step added after
    one left a gap in the numbers: neither is a step left out (WP-2407)."""
    path = tmp_path / "fit.jsonl"
    a, _ = _shared_log(path, pattern)
    _step(a, 1)
    lines = path.read_text(encoding="utf-8").splitlines(keepends=True)
    gapped = lines[-1].replace('"id":"n0002"', '"id":"n0005"')
    assert gapped != lines[-1]
    path.write_text("".join([*lines, lines[-1], gapped]), encoding="utf-8", newline="\n")

    notes: list = []
    tree = rx.RefinementTree.load(path, diagnostics=notes)
    assert notes == []
    assert tree.order == ["n0000", "n0001", "n0002", "n0005"]
    ref = rx.Refinement.from_node(tree, "head")
    ref.set_values({"instrument.zero_shift": 0.005})
    ref.set_values({"instrument.zero_shift": 0.006})
    assert tree.order[-2:] == ["n0006", "n0007"]


def test_a_line_written_twice_alike_that_stores_nan_loses_nothing(tmp_path, pattern):
    """NaN is not equal to itself, and the two lines still are (WP-2407)."""
    path = tmp_path / "fit.jsonl"
    a, _ = _shared_log(path, pattern)
    _step(a, 1)
    a.history["n0002"].scores["mine"] = float("nan")
    a.history.save(path)
    lines = path.read_text(encoding="utf-8").splitlines(keepends=True)
    (row,) = [row for row in lines if '"id":"n0002"' in row]
    assert '"mine":"NaN"' in row
    path.write_text("".join([*lines, row]), encoding="utf-8", newline="\n")
    notes: list = []
    assert rx.RefinementTree.load(path, diagnostics=notes).order[-1] == "n0002"
    assert notes == []


def test_save_rewrites_an_in_memory_tree(tmp_path, fitted):
    ref, _ = fitted
    path = tmp_path / "saved.jsonl"
    ref.history.save(path)
    loaded = rx.RefinementTree.load(path)
    assert len(loaded) == len(ref.history)


def test_head_survives_a_reload(tmp_path, pattern):
    """A reloaded tree stands where the session left it (WP-1005).

    Both halves were broken and each fails on its own: ``add`` advances HEAD in
    memory but appends no ref record, so a log written by a plain ``fit``
    reloaded with ``refs == {}`` — ``tree["head"]`` raised, and a project could
    not resume.  And ``load`` applied every node before every annotation, so a
    ``checkout`` earlier in the file overrode the nodes committed *after* it and
    HEAD came back stale.  File order is what distinguishes the two.
    """
    structure, ins = perturbed_models()
    plain = tmp_path / "plain.jsonl"
    ref = rx.Refinement(structure, ins, history=str(plain))
    ref.fit(pattern, plan=SHORT)
    assert rx.RefinementTree.load(plain).head == ref.history.head == ref.history.order[-1]

    # checkout (which annotates HEAD) then continue: the later node must win
    branched = tmp_path / "branched.jsonl"
    ref2 = rx.Refinement(*perturbed_models(), history=str(branched))
    ref2.fit(pattern, plan=SHORT)
    ref2.checkout(ref2.history.order[1])
    ref2.run_stage(pattern, rx.Stage("zero", ["instrument.zero_shift"], max_iter=5))
    loaded = rx.RefinementTree.load(branched)
    assert loaded.head == ref2.history.head == ref2.history.order[-1]

    # a tag names a node without moving HEAD, before or after a reload
    ref2.history.tag(ref2.history.order[1], "rival")
    reloaded = rx.RefinementTree.load(branched)
    assert reloaded.refs["rival"] == ref2.history.order[1]
    assert reloaded.head == ref2.history.order[-1]


def test_replay_rejects_a_different_pattern(fitted):
    ref, _ = fitted
    other = synthesize(noise_seed=99)
    with pytest.raises(ValueError, match="fingerprint"):
        replay(ref.history, ref.history.order[-1], other)


# ----------------------------------------------------------------- queries
def test_tree_queries(fitted):
    ref, _ = fitted
    tree = ref.history

    best = tree.best("rwp")
    assert best.metrics.statistics.rwp == min(
        n.metrics.statistics.rwp for n in tree.nodes.values()
        if n.metrics.statistics)

    # `tree.order[-1]`, not `tree.head`: other tests share this module-scoped
    # tree and HEAD follows whoever checked out last.
    lineage = tree.lineage(tree.order[-1])
    assert [n.id for n in lineage] == tree.order  # a single chain
    assert lineage[0].parents == []

    rows = tree.compare([n.id for n in tree.nodes.values() if n.metrics.statistics])
    assert all("rwp" in r for r in rows)

    changed = tree.diff(tree.root.id, tree.order[-1])
    assert any(p.endswith("cell.a") for p in changed)

    tree.tag(tree.root.id, "start")
    assert tree["start"].id == tree.root.id
    with pytest.raises(KeyError):
        tree["nope"]
    with pytest.raises(KeyError, match="did you mean 'start'"):
        tree["strat"]
    with pytest.raises(KeyError, match="unknown node or ref None"):
        tree[None]      # a result's node_id with history off


def test_tag_cannot_shadow_head(fitted):
    ref, _ = fitted
    with pytest.raises(ValueError, match="reserved"):
        ref.history.tag(ref.history.root.id, "head")


def test_summary_and_mermaid_render(fitted):
    ref, _ = fitted
    text = ref.history.summary()
    assert ref.history.header.tree_id in text
    assert "scale_bkg" in text
    mermaid = ref.history.to_mermaid()
    assert mermaid.startswith("graph TD")
    assert "-->" in mermaid


def test_summary_indents_a_fork_and_not_a_chain(pattern):
    """A straight history stays in one column; each branch of a fork is one
    level in (WP-1545: a 40-stage chain had been 40 levels wide)."""
    structure, ins = perturbed_models()
    ref = rx.Refinement(structure, ins)
    first = ref.fit(pattern, plan=SHORT)
    straight = ref.history.summary().splitlines()[1:]
    assert not any(ch in "".join(straight) for ch in "├└│")

    ref.fit(pattern, plan=SHORT)                 # one branch off the first fit's end
    ref.checkout(first.node_id)
    ref.fit(pattern, plan=SHORT)                 # and a second
    forked = ref.history.summary().splitlines()[1:]
    branch_starts = [s for s in forked if s.startswith(("├─ ", "└─ "))]
    assert len(branch_starts) == 2
    prefixes = [re.match(r"^(.*?)[ *]n\d{4}", s).group(1) for s in forked]
    assert max(map(len, prefixes)) == 3, "\n".join(forked)


def test_restoring_dropped_paths_warns(pattern):
    """A path that no longer exists must not vanish silently."""
    structure, ins = perturbed_models()
    ref = rx.Refinement(structure, ins)
    ref.fit(pattern, plan=SHORT)
    # shrink the background so the high-order coefficients disappear
    ref.instrument.background = BackgroundChebyshev.with_terms(2)
    with pytest.warns(UserWarning, match="no longer exist"):
        ref.run_stage(pattern, rx.Stage("zero", ["instrument.zero_shift"], max_iter=10))


def _lambda_beside_a_free_cell():
    """A free set naming λ, restored beside a cell the caller set to refine.

    The free set is the plan's (WP-2341, clause 8): a stage left λ free while
    the cell was held, and a checkout restores that set verbatim.  The cell's
    setting ``True`` frees it in the same restore, which then declines λ."""
    from tests.test_stephens import brucite

    ref = rx.Refinement(rx.Structure(phases=[brucite()]),
                        rx.Instrument.debye_scherrer(wavelength=1.5406),
                        history=False)
    path = "instrument.source.lines.0.wavelength"
    ref.set_vary("phases.0.cell.a", True)
    ref._free_paths.append(path)
    return ref, path


def _edited_from_p1(path):
    """``path`` left free under P 1, then the phase respaced to its own group."""
    from tests.test_stephens import brucite

    phase = brucite()
    p1 = phase.model_copy(update={"space_group": "P 1"}, deep=True)
    ref = rx.Refinement(rx.Structure(phases=[p1]),
                        rx.Instrument.debye_scherrer(wavelength=1.5406),
                        history=False)
    # the plan's free state, as a stage leaves it (WP-2341, clause 8); a
    # setting True would be a different claim, refused by D1 at the next fit
    assert ref._free_again([path]) == [path]
    ref.edit(structure=rx.Structure(phases=[phase]))
    return ref, path


@pytest.mark.parametrize("build", [
    pytest.param(_lambda_beside_a_free_cell, id="wavelength-beside-free-cell"),
    pytest.param(lambda: _edited_from_p1("phases.0.cell.b"), id="symmetry-tied"),
    pytest.param(lambda: _edited_from_p1("phases.0.cell.gamma"), id="locked"),
])
def test_restoring_a_declined_path_says_why_not_that_it_vanished(build):
    """A restored path the model still has, but cannot free, is declined.

    WP-2357: the restore reported λ beside a free cell, and a path a later
    edit tied or locked, as "no longer exist(s)", which is false.  The
    warning names the row's own ``held_because``, read from the listing."""
    ref, path = build()
    assert path in ref._free_paths
    with pytest.warns(UserWarning) as caught:
        rows = {r.path: r for r in ref.parameters()}
    said = [str(w.message) for w in caught]
    assert not any("no longer exist" in m for m in said), said
    reason = rows[path].held_because
    assert reason and not rows[path].free
    assert any(f"{path} ({reason})" in m and "stay fixed" in m
               for m in said), said


def test_restoring_vanished_and_declined_paths_says_each_once():
    """One restore holding both kinds warns twice: the vanished path as
    vanished, the declined one with its reason, neither in the other's list."""
    ref, lam = _lambda_beside_a_free_cell()
    gone = "phases.7.scale"                      # a phase this model never had
    ref._free_paths.append(gone)
    with pytest.warns(UserWarning) as caught:
        ref.parameters()
    said = [str(w.message) for w in caught]
    vanished = [m for m in said if "no longer exist" in m]
    declined = [m for m in said if "stay fixed" in m]
    assert len(vanished) == 1 and gone in vanished[0] and lam not in vanished[0]
    assert len(declined) == 1 and lam in declined[0] and gone not in declined[0]


# -------------------------------------------------------------------- plot
def test_branch_overlay_plot(tmp_path, pattern):
    """Write the two competing branches to tests/output/ for visual inspection."""
    plt = pytest.importorskip("matplotlib.pyplot")

    import numpy as np

    structure, ins = perturbed_models()
    ref = rx.Refinement(structure, ins)
    result = ref.fit(pattern, plan=SHORT)
    tree = ref.history
    fork = tree[result.node_id]                  # the fit's answer, its last stage

    # two plausible continuations of the same checkpoint: widen only W, or
    # free the whole TCHZ profile
    rivals = [
        rx.Stage("profile_w", ["instrument.profile.w"], max_iter=40),
        rx.Stage("profile_all", ["instrument.profile.u", "instrument.profile.v",
                                 "instrument.profile.w", "instrument.profile.x",
                                 "instrument.profile.y"], max_iter=40),
    ]
    for stage in rivals:
        ref.checkout(fork.id)
        ref.run_stage(pattern, stage)

    leaves = tree.leaves()
    assert len(leaves) == 2

    OUT.mkdir(exist_ok=True)
    fig, axes = plt.subplots(len(leaves), 1, figsize=(10, 8), sharex=True, dpi=130)
    for ax, leaf in zip(axes, leaves, strict=True):
        res = replay(tree, leaf.id, pattern)
        tt = np.asarray(res.two_theta)
        y_obs, y_calc = np.asarray(res.y_obs), np.asarray(res.y_calc)
        span = float(y_obs.max() - min(y_obs.min(), 0.0))
        offset = -0.12 * span
        ax.plot(tt, y_obs, ".", ms=2.5, color="#1f5fa8", label="observed")
        ax.plot(tt, y_calc, "-", lw=1.0, color="#c23b22", label="calculated")
        ax.plot(tt, y_obs - y_calc + offset, "-", lw=0.7, color="#4a4a4a",
                label="difference")
        ax.axhline(offset, lw=0.4, color="#bbbbbb")
        ax.set_title(f"{leaf.id}  {leaf.action.name}  "
                     f"Rwp={res.statistics.rwp:.4f}  GoF={res.statistics.gof:.2f}",
                     fontsize=9)
        ax.legend(loc="upper right", fontsize=7, frameon=False)
        ax.set_ylabel("intensity")
    axes[-1].set_xlabel(r"2$\theta$ (deg)")
    fig.suptitle(f"Rival continuations of checkpoint {fork.id} "
                 f"(Rwp={fork.metrics.statistics.rwp:.4f})", fontsize=10)
    fig.tight_layout()
    fig.savefig(OUT / "history_branches.png")
    plt.close(fig)
    assert (OUT / "history_branches.png").exists()


# ----------------------------------------------- stage arguments survive a node
def test_stage_node_carries_its_seeds(pattern):
    """A recorded stage must replay as the stage that ran (WP-1004).

    ``cherry_pick`` rebuilds a ``Stage`` from ``NodeAction``, so any stage
    argument missing there is a stage that replays *differently* — the
    extinction stage would start on the softplus dead-gradient floor and a
    Stephens stage from the all-zero block its seed exists to avoid.  Pinned on
    the recorded action and on the rendered api_call, which is what a session
    log promises is equivalent.
    """
    structure, ins = perturbed_models()
    ref = rx.Refinement(structure, ins)
    seeded = rx.Stage("scale_bkg", ["phases.*.scale", "instrument.background.*"],
                      max_iter=10, seed=1e-3, strain_seed=1000.0)
    ref.run_stage(pattern, seeded)
    action = ref.history[ref.history.order[-1]].action
    assert (action.seed, action.strain_seed) == (1e-3, 1000.0)
    assert "seed=0.001" in action.api_call()
    assert "strain_seed=1000.0" in action.api_call()
    # and through JSON, the round trip a persisted tree takes
    reloaded = rx.NodeAction.model_validate_json(action.model_dump_json())
    assert (reloaded.seed, reloaded.strain_seed) == (1e-3, 1000.0)


def test_a_cherry_pick_replays_zero_le_bail_cycles_as_zero(pattern):
    """``lebail_cycles=0`` holds the extracted intensities, and a replay that
    read it as the default 3 would re-extract them: a rule the node never ran
    (WP-2002, from the second read of its batch on PR #1050, B11.4)."""
    structure, ins = perturbed_models()
    ref = rx.Refinement(structure, ins)
    ref.fit(pattern, mode="lebail", plan=rx.RefinementPlan(stages=[
        rx.Stage("held", ["instrument.background.*"], max_iter=10,
                 lebail_cycles=0)]))
    picked = ref.history.order[-1]
    assert ref.history[picked].action.lebail_cycles == 0
    ref.cherry_pick(picked, pattern)
    assert ref.history[ref.history.order[-1]].action.lebail_cycles == 0


def test_stage_node_without_seeds_renders_unchanged(pattern):
    """An unseeded stage's api_call keeps its pre-WP-1004 Stage text exactly.

    A declared stage's 2 % windows are run_stage's own default since WP-2222,
    so its line names no window."""
    structure, ins = perturbed_models()
    ref = rx.Refinement(structure, ins)
    # the declared stages' rendered call; the closing stage is tests/test_closing_stage.py's
    ref.fit(pattern, plan=_with_settings(SHORT, closing_window_tol=None))
    node = ref.history[ref.history.order[-1]]
    assert node.action.api_call() == (
        "ref.run_stage(data, rx.Stage('cell', ['phases.*.cell.*'], max_iter=40))")


# ------------------------------- the plan settings a stage ran at (WP-2002, B1)
def _with_settings(plan, **settings):
    import dataclasses

    return dataclasses.replace(plan, **settings)


def test_a_cherry_pick_replays_the_plan_settings_the_stage_ran_at(pattern):
    """The absent-phase threshold and the correlation guard are ``run_stage``
    keywords, not ``Stage`` fields, so a node that kept only the ``Stage``
    replayed a stage run at 5σ, or with the hold off, at the default 3σ."""
    structure, ins = perturbed_models()
    ref = rx.Refinement(structure, ins)
    # the declared stages' recorded settings; the closing stage is tests/test_closing_stage.py's
    ref.fit(pattern, plan=_with_settings(SHORT, phase_support_sigma=5.0,
                                         correlation_guard=0.9, closing_window_tol=None),
            telemetry=False)
    picked = ref.history.order[-1]
    action = ref.history[picked].action
    assert (action.phase_support_sigma, action.correlation_guard) == (5.0, 0.9)
    assert action.api_call().endswith(
        "max_iter=40), correlation_guard=0.9, phase_support_sigma=5.0)")
    reloaded = rx.NodeAction.model_validate_json(action.model_dump_json())
    assert (reloaded.phase_support_sigma, reloaded.correlation_guard) == (5.0, 0.9)

    # from a working tree whose last run was at the defaults, so the replay
    # can only have read its settings off the node
    ref.run_stage(pattern, rx.Stage("bkg", ["instrument.background.*"],
                                    max_iter=5), telemetry=False)
    ref.cherry_pick(picked, pattern)
    again = ref.history[ref.history.order[-1]].action
    assert (again.phase_support_sigma, again.correlation_guard) == (5.0, 0.9)


def test_the_hold_switched_off_is_recorded_and_rendered():
    """``None`` is a setting, not an absence: the node says the hold was off
    and the rendered call switches it off again.  The node's own
    ``shift_over_esd_tol`` default is a node written before WP-2317, which ran
    no shift test, so its line names that too."""
    # the partition settings a stage writes today (WP-1542), so the line
    # carries neither (WP-1947)
    stage = rx.Stage("cell", ["phases.*.cell.*"])
    action = rx.NodeAction(kind="stage", name="cell", turn_on=["phases.*.cell.*"],
                           phase_support_sigma=None,
                           lebail_cycles=stage.lebail_cycles,
                           lebail_tol=stage.lebail_tol)
    assert action.api_call() == (
        "ref.run_stage(data, rx.Stage('cell', ['phases.*.cell.*'], "
        "max_iter=100), phase_support_sigma=None, shift_over_esd_tol=None)")
    reloaded = rx.NodeAction.model_validate_json(action.model_dump_json())
    assert reloaded.phase_support_sigma is None


def test_a_node_written_before_the_plan_settings_replays_at_the_defaults(
        tmp_path, pattern):
    """A history file from before the fields loads, renders its call as it
    always did, and cherry-picks at the 3σ and 0.98 it ran under."""
    import json

    from rietx.history.tree import RefinementTree

    path = tmp_path / "old.jsonl"
    structure, ins = perturbed_models()
    ref = rx.Refinement(structure, ins, history=path)
    # the declared stages' recorded settings; the closing stage is tests/test_closing_stage.py's
    ref.fit(pattern, plan=_with_settings(SHORT, phase_support_sigma=5.0,
                                         correlation_guard=0.9, closing_window_tol=None),
            telemetry=False)
    lines = []
    for line in path.read_text(encoding="utf-8").splitlines():
        record = json.loads(line)
        if record.get("record") == "node":
            record["node"]["action"].pop("phase_support_sigma")
            record["node"]["action"].pop("correlation_guard")
        lines.append(json.dumps(record))
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    tree = RefinementTree.load(path)
    picked = tree.order[-1]
    action = tree[picked].action
    assert (action.phase_support_sigma, action.correlation_guard) == (3.0, 0.98)
    # a node written before the window field ran at the declared 2 %, which
    # is run_stage's own default since WP-2222
    assert action.api_call() == (
        "ref.run_stage(data, rx.Stage('cell', ['phases.*.cell.*'], max_iter=40))")

    old = rx.Refinement.from_node(tree, picked)
    old.cherry_pick(picked, pattern)
    again = tree[tree.order[-1]].action
    assert (again.phase_support_sigma, again.correlation_guard) == (3.0, 0.98)


def test_replay_reads_the_report_threshold_off_the_node(pattern, monkeypatch):
    """``replay`` builds a result whose ``PHASE_UNCONSTRAINED`` is read
    against a threshold: the one the stage ran at, never the default."""
    import importlib

    # the module, which ``rietx.refine`` is not: the package exports the
    # function of that name over it
    refine_module = importlib.import_module("rietx.refine")

    structure, ins = perturbed_models()
    ref = rx.Refinement(structure, ins)
    ref.fit(pattern, plan=_with_settings(SHORT, phase_support_sigma=5.0),
            telemetry=False)
    seen = []
    build = refine_module._build_result

    def spy(*args, **kw):
        seen.append(kw.get("phase_support_sigma"))
        return build(*args, **kw)

    monkeypatch.setattr(refine_module, "_build_result", spy)
    replay(ref.history, ref.history.order[-1], pattern)
    assert seen == [5.0]


# ------------------------------------------------- user constraints (WP-1070)
def test_replay_restores_the_ties_the_node_was_recorded_under(pattern):
    """A replay under a different parameter count is not a replay.

    ``replay`` rebuilds the table from ``(structure, instrument)``, and a user
    tie is in neither — ``ParameterTable`` rederives the *symmetry* ties from
    the space group and knows nothing about a user's.  Without the register the
    recomputed node would fit one parameter more than the node it claims to
    reproduce, and the statistics it returns would be a different fit's.
    """
    plan = rx.RefinementPlan(stages=[
        *SHORT.stages,
        rx.Stage("biso", ["phases.*.atoms.*.biso"], max_iter=40)])
    structure, ins = perturbed_models()
    ref = rx.Refinement(structure, ins)
    ref.tie("phases.0.atoms.B.biso", "phases.0.atoms.La.biso", scale=2.0)
    ref.fit(pattern, plan=plan)

    node = ref.history[ref.history.order[-1]]
    assert node.state.ties["phases.0.atoms.B.biso"].terms == [
        ("phases.0.atoms.La.biso", 2.0)]
    # the source carries the freedom; the dependent is not in θ
    assert node.state.free_paths.count("phases.0.atoms.La.biso") == 1
    assert "phases.0.atoms.B.biso" not in node.state.free_paths

    again = replay(ref.history, node.id, pattern)
    assert again.statistics.rwp == pytest.approx(
        node.metrics.statistics.rwp, rel=1e-2)
    assert again.statistics.n_free_parameters == \
        node.metrics.statistics.n_free_parameters
    # the constraint is live in the replayed model, not merely recorded
    values = {p.path: p.value for p in again.parameters}
    assert values["phases.0.atoms.B.biso"] == pytest.approx(
        2.0 * values["phases.0.atoms.La.biso"])


def test_a_branch_carries_the_ties_of_the_working_tree(pattern):
    """A second working tree over the same history is the same refinement.

    ``branch`` copies the free set for this reason; the tie register is the
    other half of "what would this fit next", and a rival strategy that
    silently dropped the constraints would not be a rival — it would be a
    different problem.
    """
    structure, ins = perturbed_models()
    ref = rx.Refinement(structure, ins)
    ref.fit(pattern, plan=SHORT)
    ref.tie_equal(["phases.0.atoms.La.biso", "phases.0.atoms.B.biso"])

    rival = ref.branch()
    row = {r.path: r for r in rival.parameters()}["phases.0.atoms.B.biso"]
    assert row.tie is not None and row.tie.user
    # and it is a copy: releasing it on the rival leaves the original tied
    rival.untie("phases.0.atoms.B.biso")
    assert {r.path: r for r in ref.parameters()}["phases.0.atoms.B.biso"].tie is not None


def test_a_set_tie_node_cannot_be_cherry_picked(pattern):
    """The existing refusal covers the new kind, and says which kind it is."""
    structure, ins = perturbed_models()
    ref = rx.Refinement(structure, ins)
    ref.fit(pattern, plan=SHORT)
    ref.tie_equal(["phases.0.atoms.La.biso", "phases.0.atoms.B.biso"])
    with pytest.raises(ValueError, match="records a 'set_tie' action"):
        ref.cherry_pick(ref.history.order[-1], pattern)


def test_a_record_and_its_newline_are_one_write(tmp_path, fitted, monkeypatch):
    """A copy or a death between two writes left a whole record with no newline,
    and the next append ran on from it: the log never opened again (WP-2391)."""
    from rietx.history import store
    from rietx.schemas.history import HistoryRecord

    node = next(iter(fitted[0].history.nodes.values())).model_copy(
        update={"label": "é" * 20_000})
    writes = []

    class Watched(io.FileIO):
        def write(self, data):
            writes.append(bytes(data))
            # the system may take less than it is given
            return super().write(data[:30_000])

    def opened(self, mode, buffering=-1, **kw):
        raw = Watched(self, mode)
        return raw if buffering == 0 else io.BufferedWriter(raw)

    monkeypatch.setattr(Path, "open", opened)
    for _ in range(2):
        store.append_record(tmp_path / "log.jsonl", HistoryRecord(record="node", node=node))
    monkeypatch.undo()
    assert len(writes[0]) > 30_000 and writes[0].endswith(b"\n")
    assert [r.node.label for r in store.read_records(tmp_path / "log.jsonl")] == [node.label] * 2
