"""What a verb pays to build its parameter table (WP-2355).

Every read and edit of a ``Refinement`` builds a working table and restores
the free set onto it.  The restore once freed one path per ``set_vary`` call,
and each call ended in a full ``_rebuild``, so a verb rebuilt the table once
per free path.  The count row holds the rebuild count of one call to a
number with no term in the free paths (WP-2347 § The guard, site by site,
row A3).  No row times anything (``tests/CLAUDE.md`` § Budgets in tests).
"""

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


pytestmark = pytest.mark.xfail(strict=True, reason=(
    "WP-2355 unfixed: the restore frees one path per set_vary call; "
    "parameters() rebuilds 27 times at 25 free and 255 at 253 (b0 = 1); "
    "set_vary/set_values/hold 28/29/28 at 25 free, 256/257/256 at 253"))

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


def test_a_tie_and_a_hold_each_add_one_rebuild_and_the_free_set_none(monkeypatch):
    """``b0 + 1 + T + H + 1``: one per applied tie (``set_tie``) and one for
    the whole hold register (``set_held`` takes every path in one call)."""
    counts = []
    for k in _SIZES:
        ref = _brucites(k)
        ref.tie("phases.0.atoms.1.biso", "phases.0.atoms.0.biso")
        ref.hold("phases.0.scale")
        b0 = _constructor(monkeypatch, ref)
        n = _rebuilds(monkeypatch, ref.parameters)
        assert n == b0 + 1 + 1 + 1 + 1, (k, n, b0)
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
