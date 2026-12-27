"""What a verb pays to build its parameter table (WP-2355).

Every read and edit of a ``Refinement`` builds a working table and restores
the free set onto it.  The restore once freed one path per ``set_vary`` call,
and each call ended in a full ``_rebuild``, so a verb rebuilt the table once
per free path.  The count row holds the rebuild count of one call to a
number with no term in the free paths (WP-2347 § The guard, site by site,
row A3).  No row times anything (``tests/CLAUDE.md`` § Budgets in tests).
"""

import numpy as np
import pytest

from rietx import Instrument, Refinement, Structure
from rietx.params.vector import ParameterTable
from tests.test_stephens import brucite


def _brucites(k: int) -> Refinement:
    """``k`` copies of brucite with every path free: 13 free paths a copy."""
    structure = Structure(phases=[brucite() for _ in range(k)])
    ref = Refinement(structure, Instrument.debye_scherrer(wavelength=1.5406),
                     history=False)
    ref.set_vary("*", True)
    return ref


def _counting_rebuild(monkeypatch) -> list[int]:
    """Count ``ParameterTable._rebuild`` calls, wrapped on the class, where
    every table method looks it up."""
    calls = [0]
    real = ParameterTable._rebuild

    def counted(self):
        calls[0] += 1
        return real(self)

    monkeypatch.setattr(ParameterTable, "_rebuild", counted)
    return calls


def _rebuilds(monkeypatch, call) -> int:
    calls = _counting_rebuild(monkeypatch)
    call()
    monkeypatch.undo()
    return calls[0]


def _constructor(monkeypatch, ref: Refinement) -> int:
    """The rebuilds a bare ``ParameterTable`` build makes on this model."""
    return _rebuilds(monkeypatch,
                     lambda: ParameterTable(ref.structure, ref.instrument))


#: the two sizes: 25 and 253 free paths, the same structure duplicated
_SIZES = (1, 20)


def test_parameters_rebuilds_the_table_a_fixed_number_of_times(monkeypatch):
    """Constructor, the flag reset, the restore, and nothing per free path.

    The bound is the formula the fixed code gives, ``b0 + 1 + 1``: ``b0`` the
    constructor's own (read off a bare build), one for ``set_vary(["*"],
    False)``, one for the restore.  Ties and holds add one rebuild each and
    are absent here (the next row has them).  On the unfixed tree the restore
    made one call per free path: 27 rebuilds at 25 free, 255 at 253.
    """
    counts = []
    for k in _SIZES:
        ref = _brucites(k)
        b0 = _constructor(monkeypatch, ref)
        n = _rebuilds(monkeypatch, ref.parameters)
        assert n == b0 + 1 + 1, (k, len(ref._free_paths), n, b0)
        counts.append(n)
    assert counts[0] == counts[1]


def test_a_tie_adds_one_rebuild_and_a_hold_and_the_free_set_none(monkeypatch):
    """``b0 + 1 + T + 1``: one per applied tie (``set_tie``).  A hold is the
    setting ``vary=False`` on the model (WP-2341), which the constructor reads
    as it builds, so it adds no rebuild."""
    counts = []
    for k in _SIZES:
        ref = _brucites(k)
        ref.tie("phases.0.atoms.O.biso", "phases.0.atoms.Mg.biso")
        ref.hold("phases.0.scale")
        b0 = _constructor(monkeypatch, ref)
        n = _rebuilds(monkeypatch, ref.parameters)
        assert n == b0 + 1 + 1 + 1, (k, n, b0)
        counts.append(n)
    assert counts[0] == counts[1]


@pytest.mark.parametrize("verb", [
    pytest.param(lambda ref: ref.set_vary("phases.*.scale", False), id="set_vary"),
    pytest.param(lambda ref: ref.set_values({"phases.0.scale": 0.5}), id="set_values"),
    pytest.param(lambda ref: ref.hold("phases.0.cell.a"), id="hold"),
])
def test_every_verb_through_the_working_table_is_flat_in_free_paths(
        monkeypatch, verb):
    """The other verbs build the same working table, so their counts are the
    same at both sizes.  Their own edits add a fixed number on top, which this
    row does not spell out."""
    counts = [_rebuilds(monkeypatch, lambda k=k: verb(_brucites(k)))
              - _rebuilds(monkeypatch, lambda k=k: _brucites(k))
              for k in _SIZES]
    assert counts[0] == counts[1], counts


# --------------------------------------------- the fix moves no number (Rule 5)
def _one_path_a_call(ref: Refinement) -> ParameterTable:
    """The restore as it stood before WP-2355, kept here as the oracle: the
    free set replayed one ``set_vary`` call per path, in the recorded order."""
    table = ParameterTable(ref.structure, ref.instrument)
    ref._declare_variables(table)
    table.set_vary(["*"], False)
    ref._apply_ties(table)
    # the table holds a row set ``vary=False`` itself (WP-2341), so
    # ``held_by`` declines it here as the restore does
    for p in ref._free_paths:
        if p not in ref._ties and table.held_by(p) is None:
            table.set_vary([p], True)
    for p in table.paths_with_setting(True):
        table.set_vary([p], True)
    return table


def _assert_same_table(new: ParameterTable, old: ParameterTable) -> None:
    assert new.free_paths == old.free_paths
    assert [e.vary for e in new.entries] == [e.vary for e in old.entries]
    assert (new._C != old._C).nnz == 0
    np.testing.assert_array_equal(new._d, old._d)
    assert new._reach.shape == old._reach.shape
    assert ((new._reach != 0) != (old._reach != 0)).nnz == 0


def _tied() -> Refinement:
    ref = _brucites(3)
    ref.tie("phases.0.atoms.O.biso", "phases.0.atoms.Mg.biso")
    ref.tie_equal("phases.*.cell.a")
    ref.hold("phases.1.scale")
    return ref


def _body() -> Refinement:
    from tests.test_rigid_body import INS, Q_TRUE, body_structure

    ref = Refinement(body_structure(Q_TRUE), INS.model_copy(deep=True),
                     history=False)
    ref.set_vary("*", True)
    return ref


@pytest.mark.parametrize("build", [
    pytest.param(lambda: _brucites(3), id="plain"),
    pytest.param(_tied, id="tied"),
    pytest.param(_body, id="rigid-body"),
])
def test_one_call_restores_the_table_the_call_per_path_did(build):
    """The free set, C, d and the reach pattern equal the oracle's, at fixed
    parameters, on a plain, a tied and a rigid-body model."""
    ref = build()
    new = ref._prepare_table(restore=True)
    _assert_same_table(new, _one_path_a_call(ref))
    if build is _body:
        assert new.derived, "the rigid-body case must carry a derived block"


def test_a_free_cell_still_declines_lambda_in_one_call():
    """The cell-before-λ order (``ParameterTable.wavelength_pin``).  λ set to
    refine, then the cell: both settings are ``True``, and the restore frees
    them in one call in entry order, so the cell is free before λ is asked
    and λ is declined, as the one-at-a-time replay declined it."""
    ref = _brucites(1)
    ref.set_vary("*", None)
    lam = "instrument.source.lines.0.wavelength"
    assert ref.set_vary(lam, True) == [lam]
    ref.set_vary("phases.0.cell.a", True)
    new = ref._prepare_table(restore=True)
    assert {lam, "phases.0.cell.a"} <= set(new.paths_with_setting(True))
    _assert_same_table(new, _one_path_a_call(ref))
    assert lam not in new.free_paths and "phases.0.cell.a" in new.free_paths


def test_a_literal_is_a_lookup_with_the_sweep_s_answer():
    """Part 2: a call of literals finds its rows through ``_paths`` and
    answers what an ``fnmatch`` sweep over every row did, in entry order:
    tied, locked and held rows declined, an unknown path ignored, and a
    pattern among the globs still sweeping."""
    import fnmatch

    ref = _tied()
    table = ref._prepare_table(restore=False)
    rows = [e.path for e in table.entries]
    asked = [*rows[::-1], "phases.9.scale", "phases.0.atoms.O.biso"]

    def swept(globs, vary):
        return [e.path for e in table.entries
                if any(fnmatch.fnmatchcase(e.path, g) for g in globs)
                and e.tie is None and not e.locked and not (vary and e.held)]

    for globs in (asked, [*asked, "phases.1.cell.*"], ["phases.1.scale"]):
        assert table.would_free(globs) == swept(globs, True)
        # and set_vary's one addition, λ declined beside a free cell
        expected = swept(globs, True)
        if any(".cell." in p for p in expected):
            expected = [p for p in expected if not p.endswith(".wavelength")]
        table.set_vary(["*"], False)
        assert table.set_vary(globs, True) == expected


def _reach_row_by_row(table: ParameterTable):
    """``_rebuild_derived``'s reach as it stood before WP-2355, the oracle:
    each output row the union of its inputs' rows, added one at a time."""
    from scipy import sparse

    reach = (abs(table._C) > 0.0).astype(np.float64).tolil()
    for block, (ins, outs) in zip(table.derived, table._derived_idx, strict=True):
        pattern = block.reach_pattern()
        for r, out in enumerate(outs):
            row = sparse.csr_matrix((1, reach.shape[1]), dtype=np.float64)
            for k in np.flatnonzero(pattern[r]):
                row = row + reach[int(ins[k])].tocsr()
            reach[int(out)] = (abs(row) > 0.0).astype(np.float64)
    return reach.tocsr()


def _acridines(k: int) -> ParameterTable:
    from tests.test_body_misfit import _acridine
    from tests.test_rigid_body import INS

    one = _acridine().phases[0]
    return ParameterTable(Structure(phases=[one.model_copy(deep=True)
                                            for _ in range(k)]), INS)


def _parent_cell_child() -> ParameterTable:
    """A cell block before the distortion block that reads its outputs."""
    from tests.test_parent_cell import REFUSED_FIVE, _child

    return ParameterTable(Structure(phases=[_child(*REFUSED_FIVE[0][0]).phase]),
                          Instrument.debye_scherrer(wavelength=1.5406))


def _formula() -> ParameterTable:
    ref = _brucites(1)
    ref.add_variable("t", 0.5)
    ref.tie("phases.0.atoms.O.biso", expression="2*t + 0.1")
    return ref._prepare_table(restore=True)


def _chained() -> ParameterTable:
    """Two blocks where the second reads the first's output, the order
    ``add_derived`` allows and the reach must follow.  Each holds its outputs
    where they stand; only the declared pattern is under test."""
    from rietx.params.derived import DerivedBlock

    class Hold(DerivedBlock):
        def __init__(self, inputs, outputs, pattern, at):
            self.inputs, self.outputs = tuple(inputs), tuple(outputs)
            self._pattern, self._at = np.asarray(pattern, dtype=bool), np.asarray(at)

        def evaluate(self, x):
            return self._at.copy()

        def jacobian(self, x):
            return np.zeros(self._pattern.shape)

        def evaluate_traced(self, x):
            return [float(v) for v in self._at]

        def reach_pattern(self):
            return self._pattern

    table = ParameterTable(Structure(phases=[brucite()]),
                           Instrument.debye_scherrer(wavelength=1.5406))

    def at(paths):
        return [table.entries[table._paths[q]].value for q in paths]

    first = ["phases.0.atoms.Mg.x", "phases.0.atoms.Mg.y"]
    table.add_derived(Hold(["phases.0.cell.a", "phases.0.scale"], first,
                           [[True, False], [True, True]], at(first)))
    second = ["phases.0.atoms.Mg.z"]
    table.add_derived(Hold([first[0], "phases.0.cell.c"], second,
                           [[True, True]], at(second)))
    return table


@pytest.mark.parametrize("build", [
    pytest.param(_chained, id="chained"),
    pytest.param(lambda: _body()._prepare_table(restore=True), id="one-body"),
    pytest.param(lambda: _acridines(2), id="two-bodies"),
    pytest.param(_parent_cell_child, id="parent-cell"),
    pytest.param(_formula, id="formula-tie"),
])
@pytest.mark.parametrize("free", ["*", "phases.*.scale"])
def test_the_derived_reach_is_one_product_with_the_row_by_row_pattern(build, free):
    """Part 3: the same boolean pattern as the row-by-row union, at two free
    sets, on each kind of derived block."""
    table = build()
    assert table.derived
    table.set_vary(["*"], False)
    table.set_vary([free], True)
    old = _reach_row_by_row(table)
    assert table._reach.shape == old.shape
    assert ((table._reach != 0) != (old != 0)).nnz == 0
    assert set(np.unique(table._reach.data)) <= {1.0}
