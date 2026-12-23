"""Issue #2466: the CIF of a distorted structure with no moments states its parent, and reads back.

A displacive child (``magnetic_supercell`` on a displacive candidate, or
``displacive_statement``) is a nuclear structure.  What is pinned here:

* its file is a nuclear one: the parent's symbol and the transform, no magnetic
  loop and no propagation vector, with ``cif_mag.dic`` named for the two items;
* a phase with a moment on any atom keeps the magnetic file it had;
* where the child's group has no tabulated type in the file's axes, the read
  rebuilds ``Phase.parent_cell`` from the printed cell and those two items,
  to the printed digits, and the phase predicts the pattern it was written from;
* where the group has a type the phase is read as before, and the parent left
  behind is named;
* a parent the file's own operations or cell contradict is refused.
"""

from __future__ import annotations

import re
from fractions import Fraction

import gemmi
import numpy as np
import pytest

import rietx as rx
from rietx.crystallography import metric, parent_record
from rietx.crystallography.cif import structure_from_cif
from rietx.crystallography.magnetic import isotropy
from rietx.crystallography.magnetic import supercell as sc
from rietx.crystallography.magnetic.operators import parse_transform
from rietx.crystallography.representation.distortion import displacive_statement
from rietx.crystallography.symmetry import _closest_type, resolve_group
from rietx.schemas.structure import Structure
from tests.test_parent_cell import (
    CELL_NAMES,
    INSTRUMENT,
    REFUSED_FIVE,
    TWO_THETA,
    _candidates,
    _cell,
    _child,
    _lamno3,
    _one_atom,
)

pytestmark = pytest.mark.xdist_group("parent-cell")   # the LaMnO₃ candidates, once

FIVE = [pytest.param(case, id=f"{case[0]}{case[1]}{case[2]}".replace(" ", ""))
        for case, _, _ in REFUSED_FIVE]
SYMBOL, TRANSFORM = parent_record.WRITTEN_TAGS
H = Fraction(1, 2)

#: One parent per crystal system and centring beside the shipped Pnma, with the
#: k at which some child's group has no tabulated type in its cell.
TOYS = (
    ("P m -3 m", (3.9, 3.9, 3.9, 90, 90, 90), (H, H, 0)),
    ("I 4/m m m", (3.9, 3.9, 12.6, 90, 90, 90), (H, H, 0)),
    ("P 63/m m c", (5.0, 5.0, 8.0, 90, 90, 120), (H, 0, 0)),
    ("C 1 2/m 1", (10.455, 3.591, 6.051, 90, 106.94, 90), (0, 0, H)),
)


def _write(phase, path):
    Structure(phases=[phase]).to_cif(path)
    return path


def _read(path):
    found = []
    return structure_from_cif(path, diagnostics=found).phases[0], found


def _values(cell) -> np.ndarray:
    return np.array([getattr(cell, n).value for n in CELL_NAMES])


def _tags(path) -> set[str]:
    out: set[str] = set()
    for item in gemmi.cif.read(str(path)).sole_block():
        out |= {item.pair[0]} if item.pair else set(item.loop.tags if item.loop else ())
    return out


def _edit(path, **changes):
    """Replace each named cell item or tag's value in the file's text."""
    text = path.read_text(encoding="utf-8")
    for tag, value in changes.items():
        text, n = re.subn(rf"(?m)^{re.escape(tag)}\s.*$", f"{tag} {value}", text)
        assert n == 1, tag
    path.write_text(text, encoding="utf-8")
    return path


def _strained(phase, amplitude: float):
    """``phase`` with every strain its group allows set to ``amplitude``."""
    record = phase.parent_cell
    basis = _basis(phase)
    p, _ = parse_transform(record.transform)
    child = metric.cell_from_metric(metric.child_metric(
        _values(record.cell), [[float(v) for v in row] for row in p],
        [amplitude] * len(basis), basis))
    return phase.model_copy(update={
        "cell": _cell([float(v) for v in child]),
        "parent_cell": record.model_copy(update={"strain": [
            rx.Parameter(value=amplitude) for _ in basis]})})


def _basis(phase):
    from rietx.crystallography.symmetry import cell_constraints, get_spacegroup

    parent = get_spacegroup(phase.parent_cell.space_group)
    p, _ = parse_transform(phase.parent_cell.transform)
    child = resolve_group(phase.space_group, phase.symmetry_operations)
    return metric.strain_basis(
        metric.rotations_of(parent),
        metric.in_parent_basis(p, metric.rotations_of(child)),
        cell_constraints(parent).fixed_angles)


# ---------------------------------------------------------------------------
# what is written
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("case", FIVE[:2])
def test_a_displacive_child_is_written_as_a_nuclear_structure(case, tmp_path):
    phase = _child(*case).phase
    assert phase.magnetic_symmetry.parent.propagation_vectors is not None
    path = _write(phase, tmp_path / "c.cif")
    block = gemmi.cif.read(str(path)).sole_block()
    assert gemmi.cif.as_string(block.find_value(SYMBOL)) == "P n m a"
    assert gemmi.cif.as_string(block.find_value(TRANSFORM)) == phase.parent_cell.transform
    tags = _tags(path)
    assert {t for t in tags if t.startswith("_parent")} == {SYMBOL, TRANSFORM}
    assert not [t for t in tags if "magn" in t or "moment" in t]
    names = [gemmi.cif.as_string(v)
             for v in block.find_values("_audit_conform_dict_name")]
    assert names == ["cif_core.dic", "cif_mag.dic"]


def test_a_statement_child_states_its_parent_in_the_setting_rietx_reads(tmp_path):
    """A bare two-origin symbol goes out as the origin rietx used."""
    parent = _one_atom("F d -3 m", (8.0, 8.0, 8.0, 90, 90, 90), (0.125, 0.125, 0.125))
    candidate = next(c for c in isotropy.distortion_candidates(parent, (0, 0, 0))
                     if c.child is not None)
    phase = displacive_statement(parent, candidate=candidate).phase
    assert phase.parent_cell.space_group == "F d -3 m"
    block = gemmi.cif.read(str(_write(phase, tmp_path / "s.cif"))).sole_block()
    assert gemmi.cif.as_string(block.find_value(SYMBOL)) == "F d -3 m:1"


def _lamno3_modes_child():
    """LaMnO3's displacive child at k = (1/2, 0, 0), stated as modes."""
    parent = _lamno3()
    la = parent.atoms[0]
    candidate = next(c for c in isotropy.distortion_candidates(parent, (H, 0, 0), sites=[la.label])
                     if c.child is not None)
    phase = displacive_statement(parent, candidate=candidate).phase
    assert phase.distortion_modes is not None and phase.parent_cell is not None
    return phase


def test_a_child_stated_as_modes_names_its_parent_with_no_parent_cell(tmp_path):
    """``Phase`` accepts ``distortion_modes`` with ``parent_cell=None``, the state
    for refining the child's own cell; the file still states the parent, as it
    does with ``parent_cell``."""
    phase = _lamno3_modes_child()
    stated = _tags(_write(phase, tmp_path / "with.cif"))
    assert {SYMBOL, TRANSFORM} <= stated
    bare = phase.model_copy(update={"parent_cell": None})
    path = _write(bare, tmp_path / "without.cif")
    block = gemmi.cif.read(str(path)).sole_block()
    assert {SYMBOL, TRANSFORM} <= _tags(path)
    assert gemmi.cif.as_string(block.find_value(SYMBOL)) == "P n m a"
    assert (gemmi.cif.as_string(block.find_value(TRANSFORM))
            == phase.distortion_modes.transform)
    with_cell = gemmi.cif.read(str(tmp_path / "with.cif")).sole_block()
    assert (gemmi.cif.as_string(with_cell.find_value(TRANSFORM))
            == gemmi.cif.as_string(block.find_value(TRANSFORM)))


def test_modes_and_a_parent_cell_that_name_different_parents_are_refused(tmp_path):
    """``model_copy`` skips ``Phase``'s own check, so the writer asks again and
    names both records."""
    phase = _lamno3_modes_child()
    other = phase.parent_cell.model_copy(update={"space_group": "P m m m"})
    path = tmp_path / "d.cif"
    with pytest.raises(ValueError, match="name different parents") as caught:
        _write(phase.model_copy(update={"parent_cell": other}), path)
    message = str(caught.value)
    assert "distortion_modes.parent_space_group" in message
    assert "parent_cell.space_group" in message and "'P m m m'" in message
    assert not path.exists()
    shifted = phase.parent_cell.model_copy(update={"transform": "2a,b,c;0,0,0"})
    with pytest.raises(ValueError, match="different \\(P, p\\)"):
        _write(phase.model_copy(update={"parent_cell": shifted}), path)


def _magnetic_child():
    parent = _lamno3()
    mn = next(a for a in parent.atoms if a.species.startswith("Mn"))
    cand = next(c for c in isotropy.candidates(
        parent.space_group, (mn.x.value, mn.y.value, mn.z.value), (0.5, 0.5, 0)).candidates
        if c.irrep_label == "S1" and c.direction.label == "(rank 2)#3")
    return sc.magnetic_supercell(parent, cand, nuclear_group="magnetic",
                                 magnetic_species=["Mn"], ion="Mn3+").phase


def test_a_phase_with_a_moment_keeps_the_magnetic_file(tmp_path):
    """The nuclear block is for a grey group with no moment on any atom.  A
    magnetic child, and a magnetic group on atoms with none, are neither."""
    phase = _magnetic_child()
    assert phase.parent_cell is not None and not parent_record.is_nuclear(phase)
    bare = phase.model_copy(update={"atoms": [
        a.model_copy(update={"moment": None}) for a in phase.atoms]})
    assert not parent_record.is_nuclear(bare)
    for each in (phase, bare):
        tags = _tags(_write(each, tmp_path / "m.cif"))
        assert "_space_group_symop_magn_operation.xyz" in tags
        # the magnetic half states the parent record, its k included, as magCIF
        # states one (``magcif.write_magnetic_block``); the nuclear block's two
        # items are not written beside it a second time
        assert sorted(t for t in tags if t.startswith("_parent")) == [
            "_parent_propagation_vector.id", "_parent_propagation_vector.kxkykz",
            "_parent_space_group.child_transform_Pp_abc",
            "_parent_space_group.name_H-M_alt"]


def test_a_child_named_by_its_magnetic_group_alone_keeps_the_loops(tmp_path):
    """At ``nuclear_group="parent"``, the default, the phase's space group is the
    parent's, and the grey group is the one record of the child's own.  Leaving
    the loops out would write every such child as the parent."""
    groups = set()
    for cand in _candidates((0, 0, 0)):
        named = sc.magnetic_supercell(_lamno3(), cand, nuclear_group="magnetic").phase
        assert parent_record.is_nuclear(named)
        phase = sc.magnetic_supercell(_lamno3(), cand).phase
        if named.space_group == _lamno3().space_group:
            assert parent_record.is_nuclear(phase)      # it lost no operation
            continue
        assert phase.magnetic_symmetry.group().is_grey
        assert not parent_record.is_nuclear(phase)
        path = _write(phase, tmp_path / "d.cif")
        assert not [t for t in _tags(path) if t.startswith("_parent")]
        back, _ = _read(path)
        groups.add(tuple(sorted(back.magnetic_symmetry.operations)))
    assert len(groups) > 1      # the files still tell the children apart


def test_a_parent_the_phase_contradicts_is_refused_before_a_file_is_written(tmp_path):
    phase = sc.magnetic_supercell(_lamno3(), _candidates((0, 0, 0))[0],
                                  nuclear_group="magnetic").phase
    magnetic = phase.magnetic_symmetry
    wrong = phase.model_copy(update={"magnetic_symmetry": magnetic.model_copy(update={
        "parent": magnetic.parent.model_copy(update={"space_group": "P m m m"})})})
    path = tmp_path / "w.cif"
    with pytest.raises(ValueError, match="not a child of") as caught:
        _write(wrong, path)
    assert repr(phase.name) in str(caught.value) and not path.exists()


def test_a_plain_phase_states_no_parent_and_no_magnetic_dictionary(tmp_path):
    path = _write(_lamno3(), tmp_path / "p.cif")
    assert not [t for t in _tags(path) if t.startswith("_parent")]
    assert "cif_mag.dic" not in path.read_text(encoding="utf-8")


# ---------------------------------------------------------------------------
# what reads back
# ---------------------------------------------------------------------------

def _assert_back(phase, back):
    record, got = phase.parent_cell, back.parent_cell
    assert (got.space_group, got.transform) == (record.space_group, record.transform)
    np.testing.assert_allclose(_values(got.cell), _values(record.cell), rtol=1e-12)
    np.testing.assert_allclose(_values(back.cell), _values(phase.cell), rtol=1e-12)
    np.testing.assert_allclose([s.value for s in got.strain],
                               [s.value for s in record.strain], atol=1e-12)
    assert not any(s.vary for s in got.strain)
    assert back.symmetry_operations == phase.symmetry_operations
    assert back.magnetic_symmetry is None


@pytest.mark.parametrize("strain", [0.0, 0.004])
@pytest.mark.parametrize("case", FIVE)
def test_the_five_pnma_children_read_back_with_their_parent(case, strain, tmp_path):
    phase = _child(*case).phase
    if strain:
        phase = _strained(phase, strain)
    back, found = _read(_write(phase, tmp_path / "c.cif"))
    _assert_back(phase, back)
    if not strain:
        assert all(s.value == 0.0 for s in back.parent_cell.strain)
    assert not [d for d in found if d.code.startswith("CIF_")]


def test_the_phase_read_back_predicts_the_pattern_it_was_written_from(tmp_path):
    phase = _strained(_child(*REFUSED_FIVE[0][0]).phase, 0.004)
    back, _ = _read(_write(phase, tmp_path / "c.cif"))
    back = back.model_copy(update={"scale": phase.scale})
    y, again = (np.asarray(rx.Refinement(Structure(phases=[p]), INSTRUMENT,
                                         history=False).predict(TWO_THETA))
                for p in (phase, back))
    assert np.abs(again - y).max() < 1e-10 * y.max()


@pytest.mark.parametrize("symbol,cell,k", TOYS, ids=[t[0].replace(" ", "") for t in TOYS])
def test_children_of_other_crystal_systems_read_back(symbol, cell, k, tmp_path):
    """Every displacive child of a one-atom parent, whichever way it is read."""
    parent = _one_atom(symbol, cell, (0.0, 0.0, 0.0))
    rebuilt = 0
    for cand in isotropy.candidates(symbol, (0, 0, 0), k, kind="displacive").candidates:
        phase = sc.magnetic_supercell(parent, cand, nuclear_group="magnetic").phase
        back, found = _read(_write(phase, tmp_path / "c.cif"))
        if phase.parent_cell is not None:
            _assert_back(phase, back)
            rebuilt += 1
        else:
            assert back.parent_cell is None
            assert "CIF_PARENT_NOT_KEPT" in {d.code for d in found}
    assert rebuilt


@pytest.mark.parametrize("esd", [2e-5, 3e-4, 2.5e-3])
def test_a_cell_rounded_beside_its_su_reads_back_within_it(esd, tmp_path):
    """A refined cell is printed to its su, so it misses the child's symmetry by
    the rounding.  No strain comes from that, and a planted one is kept."""
    for amplitude in (0.0, 0.004):
        phase = _strained(_child(*REFUSED_FIVE[0][0]).phase, amplitude)
        cell = phase.cell.model_copy(update={
            n: getattr(phase.cell, n).model_copy(update={"stderr": esd})
            for n in CELL_NAMES if getattr(phase.cell, n).value != 90.0})
        path = _write(phase.model_copy(update={"cell": cell}), tmp_path / "e.cif")
        assert "(" in gemmi.cif.read(str(path)).sole_block().find_value("_cell_length_b")
        back, found = _read(path)
        got = back.parent_cell
        assert np.abs(_values(got.cell) - _values(phase.parent_cell.cell)).max() < esd
        (strain,) = got.strain
        if amplitude:
            assert abs(strain.value - amplitude) < esd
        else:
            assert strain.value == 0.0
        assert not [d for d in found if d.code == "CIF_CELL_TIE_CORRECTED"]


def test_an_su_in_its_own_item_counts_as_one_in_the_value(tmp_path):
    phase = _child(*REFUSED_FIVE[0][0]).phase
    path = _write(phase, tmp_path / "s.cif")
    text = path.read_text(encoding="utf-8")
    for n in CELL_NAMES:
        tag = f"_cell_{'length' if n in 'abc' else 'angle'}_{n}"
        text = re.sub(rf"(?m)^{tag}\s.*$",
                      f"{tag} {getattr(phase.cell, n).value:.3f}\n{tag}_su 0.002", text)
    path.write_text(text, encoding="utf-8")
    back, found = _read(path)
    assert back.parent_cell.strain[0].value == 0.0
    assert not [d for d in found if d.code == "CIF_CELL_TIE_CORRECTED"]


@pytest.mark.parametrize("planted", [8e-6, 2e-5])
def test_a_strain_the_digits_show_is_kept_however_small(planted, tmp_path):
    """rietx prints a cell without an su in full, so its file shows a strain of a
    few parts per million, and no tolerance of ours sets it to zero."""
    phase = _strained(_child(*REFUSED_FIVE[0][0]).phase, planted)
    back, _ = _read(_write(phase, tmp_path / "c.cif"))
    (strain,) = back.parent_cell.strain
    assert strain.value == pytest.approx(planted, rel=1e-6)


def _print_rounded(path, phase, on_lengths, on_angles, su):
    """Print the cell to those decimals, with ``(1)`` where ``su``; the printed
    values and each one's precision."""
    values, sigma, items = [], [], {}
    for n in CELL_NAMES:
        true = getattr(phase.cell, n).value
        digits = on_lengths if n in "abc" else on_angles
        text = f"{true:.{digits}f}"
        given = su and not (n not in "abc" and abs(true - 90.0) < 1e-9)
        values.append(float(text))
        sigma.append(10.0 ** -digits * (1.0 if given else 0.5))
        items[f"_cell_{'length' if n in 'abc' else 'angle'}_{n}"] = (
            text + ("(1)" if given else ""))
    _edit(path, **items)
    return np.array(values), np.array(sigma)


def _free_fit(phase, printed, sigma, *, strained=True):
    """The symmetric cell nearest the printed one, by an optimiser that shares
    nothing with the reader: over the parent's edges and, with ``strained``,
    every strain.  Returns the cell and its weighted misfit."""
    from scipy.optimize import least_squares

    basis = _basis(phase)
    p = [[float(v) for v in row] for row in parse_transform(phase.parent_cell.transform)[0]]
    edges = _values(phase.parent_cell.cell)[:3]
    held = [s.value for s in phase.parent_cell.strain]

    def cell(x):
        strains = list(x[3:]) if strained else [0.0] * len(basis)
        return np.array(metric.cell_from_metric(metric.child_metric(
            [*x[:3], 90.0, 90.0, 90.0], p, strains, basis)))

    fit = least_squares(lambda x: (cell(x) - printed) / sigma,
                        [*edges, *(held if strained else [])], x_scale="jac",
                        xtol=1e-15, ftol=1e-15, gtol=1e-15)
    return cell(fit.x), 2 * fit.cost


@pytest.mark.parametrize("su", [True, False], ids=["su", "no-su"])
@pytest.mark.parametrize("case", FIVE)
def test_the_cell_read_is_the_nearest_with_the_strains_it_keeps(case, su, tmp_path):
    """A strain is zero only where the file does not show it.

    The fitted strain was set to zero below what the coarse angles could give
    it, and the other terms were left as fitted beside it, so a length printed
    to five decimals moved by 4 su and one printed to six by thousands.  Each
    rounded cell is read and compared with a free fit made apart from the
    reader, which also says that the reader's own fit reached its minimum."""
    path = _write(_child(*case).phase, tmp_path / "c.cif")
    text = path.read_text(encoding="utf-8")
    zeroed = kept = 0
    for amplitude in (0.0, 4e-5, 1.5e-3):
        phase = _strained(_child(*case).phase, amplitude)
        for digits in ((3, 0), (4, 1), (5, 1), (5, 3), (6, 0), (6, 3), (6, 4)):
            path.write_text(text, encoding="utf-8")
            printed, sigma = _print_rounded(path, phase, *digits, su)
            back, _ = _read(path)
            got = _values(back.cell)
            misfit = float((((got - printed) / sigma) ** 2).sum())
            strains = [s.value for s in back.parent_cell.strain]
            free, least = _free_fit(phase, printed, sigma)
            if any(s == 0.0 for s in strains):
                zeroed += 1
                assert np.abs((got - printed) / sigma).max() <= 1 + 1e-6, (amplitude, digits)
                _, least = _free_fit(phase, printed, sigma, strained=False)
            else:
                kept += 1
                assert np.abs((got - free) / sigma).max() < 1e-3, (amplitude, digits)
            assert misfit <= least + 1e-6 * max(least, 1.0), (amplitude, digits)
    assert kept
    assert zeroed or not back.parent_cell.strain


def test_of_several_strains_only_those_the_digits_show_are_kept(tmp_path):
    """One strain the file shows stays beside others it does not show, which are
    zero together, and the cell is fitted again without those."""
    parent = _one_atom("P m -3 m", (3.9, 3.9, 3.9, 90, 90, 90), (0.0, 0.0, 0.0))
    seen = 0
    for cand in isotropy.candidates("P m -3 m", (0, 0, 0), (H, H, 0),
                                    kind="displacive").candidates:
        phase = sc.magnetic_supercell(parent, cand, nuclear_group="magnetic").phase
        if phase.parent_cell is None or len(phase.parent_cell.strain) < 2:
            continue
        basis = _basis(phase)
        p = [[float(v) for v in row]
             for row in parse_transform(phase.parent_cell.transform)[0]]
        for shown in (None, *range(len(basis))):
            strains = [0.004 if j == shown else 0.0 for j in range(len(basis))]
            cell = _cell([float(v) for v in metric.cell_from_metric(metric.child_metric(
                _values(phase.parent_cell.cell), p, strains, basis))])
            path = _write(phase.model_copy(update={
                "cell": cell, "parent_cell": phase.parent_cell.model_copy(update={
                    "strain": [rx.Parameter(value=v) for v in strains]})}),
                tmp_path / "c.cif")
            printed, sigma = _print_rounded(
                path, phase.model_copy(update={"cell": cell}), 4, 2, True)
            back, _ = _read(path)
            got = [s.value for s in back.parent_cell.strain]
            assert got == pytest.approx(strains, abs=2e-4)
            assert [j for j, v in enumerate(got) if v != 0.0] == (
                [] if shown is None else [shown])
            assert np.abs((_values(back.cell) - printed) / sigma).max() <= 1 + 1e-6
            seen += 1
    assert seen


def _half_half_half(cell, index):
    """A displacive child of a tetragonal or cubic parent at (1/2, 1/2, 1/2)."""
    symbol = "P m -3 m" if cell[0] == cell[2] else "P 4/m m m"
    candidate = isotropy.candidates(
        symbol, (0, 0, 0), (H, H, H), kind="displacive").candidates[index]
    return sc.magnetic_supercell(_one_atom(symbol, cell, (0.0, 0.0, 0.0)), candidate,
                                 nuclear_group="magnetic").phase


def _with_strains(phase, strains):
    p = [[float(v) for v in row] for row in parse_transform(phase.parent_cell.transform)[0]]
    cell = metric.cell_from_metric(metric.child_metric(
        _values(phase.parent_cell.cell), p, strains, _basis(phase)))
    return phase.model_copy(update={
        "cell": _cell([float(v) for v in cell]),
        "parent_cell": phase.parent_cell.model_copy(update={
            "strain": [rx.Parameter(value=v) for v in strains]})})


def test_a_length_that_prints_short_does_not_hide_a_strain(tmp_path):
    """rietx prints each number in full, so 7.8 beside lengths of fifteen digits
    is 7.8 and not 7.80(5): the file comes back as the phase it was written from."""
    strains = [0.0, 3e-4]
    phase = _with_strains(_half_half_half((3.9, 3.9, 8.0, 90, 90, 90), 3), strains)
    path = _write(phase, tmp_path / "c.cif")
    printed = [len(re.search(rf"(?m)^_cell_length_{n}\s+(\S+)", path.read_text(
        encoding="utf-8")).group(1)) for n in "abc"]
    assert min(printed) <= 4 and max(printed) > 12, printed
    back, found = _read(path)
    assert [s.value for s in back.parent_cell.strain] == pytest.approx(strains, abs=1e-10)
    assert _values(back.cell) == pytest.approx(_values(phase.cell), abs=1e-10)

    # and a cell read from rounded digits is the same after it is written again
    items = zip(CELL_NAMES, ("7.69", "5.43", "5.43", "60.00", "45.00", "45.00"), strict=True)
    path = _edit(_write(_half_half_half((3.9, 3.9, 3.9, 90, 90, 90), 3), tmp_path / "d.cif"),
                 **{f"_cell_{'length' if n in 'abc' else 'angle'}_{n}": v for n, v in items})
    first, _ = _read(path)
    again, _ = _read(_write(first, tmp_path / "e.cif"))
    assert _values(again.cell) == pytest.approx(_values(first.cell), abs=1e-10)
    assert [s.value for s in again.parent_cell.strain] == pytest.approx(
        [s.value for s in first.parent_cell.strain], abs=1e-10)


def test_strains_that_can_stand_in_for_each_other_are_both_kept(tmp_path):
    """Either strain alone fits these digits and neither may go with the other, so
    the file does not say which is zero and both stay as fitted."""
    child = _half_half_half((3.9, 3.9, 40.0, 90, 90, 90), 3)
    items = zip(CELL_NAMES, ("7.7415(4)", "5.4780(6)", "39.9164(2)", "86(4)", "84(1)", "45(1)"),
                strict=True)
    path = _edit(_write(child, tmp_path / "c.cif"),
                 **{f"_cell_{'length' if n in 'abc' else 'angle'}_{n}": v for n, v in items})
    back, _ = _read(path)
    strains = [s.value for s in back.parent_cell.strain]
    assert len(strains) == 2 and all(strains), strains
    printed = np.array([7.7415, 5.4780, 39.9164, 86, 84, 45])
    sigma = np.array([4e-4, 6e-4, 2e-4, 4, 1, 1])
    free, _ = _free_fit(back, printed, sigma)
    assert _values(back.cell) == pytest.approx(free, abs=1e-6)


def test_a_value_off_with_every_strain_does_not_keep_one(tmp_path):
    """With one length misprinted by two last digits no strain brings every value
    within its half digit, so the misprint is no evidence for one, and round-off
    is not kept as a strain."""
    phase = _strained(_child(*REFUSED_FIVE[0][0]).phase, 0.0)
    path = _write(phase, tmp_path / "c.cif")
    printed, _ = _print_rounded(path, phase, 5, 3, False)
    back, found = _read(_edit(path, _cell_length_a=f"{printed[0] + 2e-5:.5f}"))
    assert "CIF_CELL_TIE_CORRECTED" in {d.code for d in found}
    assert [s.value for s in back.parent_cell.strain] == [0.0]


def test_a_trial_that_leaves_the_metrics_zeroes_nothing(tmp_path):
    """Without one of its strains this cell has no fit on the metrics and the
    trial gives NaN, which agrees with no printed value: the strain stays."""
    candidate = isotropy.candidates("P 63/m m c", (0, 0, 0), (H, 0, H),
                                    kind="displacive").candidates[0]
    parent = _one_atom("P 63/m m c", (5.0, 5.0, 30.0, 90, 90, 120), (0.0, 0.0, 0.0))
    child = sc.magnetic_supercell(parent, candidate, nuclear_group="magnetic").phase
    cell = (9.884901617191963, 4.93719651827122, 30.04740004007654,
            94.71254953098945, 80.6, 119.9648393565776)
    path = _edit(_write(child, tmp_path / "c.cif"),
                 **{f"_cell_{'length' if n in 'abc' else 'angle'}_{n}": repr(v)
                    for n, v in zip(CELL_NAMES, cell, strict=True)})
    back, _ = _read(path)
    assert _values(back.cell) == pytest.approx(cell, abs=1e-9)
    assert [s.value for s in back.parent_cell.strain] == pytest.approx(
        [0.00100247, -0.00096244], abs=1e-8)


# ---------------------------------------------------------------------------
# a child whose group is tabulated
# ---------------------------------------------------------------------------

def test_a_named_child_reads_as_before_and_the_parent_is_not_dropped_unsaid(tmp_path):
    """The same file with the two parent items removed gives the same phase."""
    candidate = next(c for c in isotropy.distortion_candidates(
        _lamno3(), (0.5, 0, 0), sites=[_lamno3().atoms[0].label]) if c.child is not None)
    phase = displacive_statement(_lamno3(), candidate=candidate).phase
    assert phase.parent_cell is not None
    path = _write(phase, tmp_path / "s.cif")
    back, found = _read(path)
    (said,) = [d for d in found if d.code == "CIF_PARENT_NOT_KEPT"]
    assert said.level == "info" and said.where == ["phases.0.parent_cell"]
    assert "P n m a" in said.message and phase.parent_cell.transform in said.message
    assert "displacive_statement" in said.suggestion

    lines = path.read_text(encoding="utf-8").splitlines(keepends=True)
    path.write_text("".join(ln for ln in lines if not ln.startswith("_parent")),
                    encoding="utf-8")
    without, silent = _read(path)
    assert without == back
    assert "CIF_PARENT_NOT_KEPT" not in {d.code for d in silent}


@pytest.mark.parametrize("tag,value,why", [
    (TRANSFORM, "?", TRANSFORM),
    (SYMBOL, "'P n m q'", "P n m q"),
    (TRANSFORM, "'a,b'", "was not read"),
    (TRANSFORM, "'a,b,c;1/0,0,0'", "was not read"),
    (TRANSFORM, "'0.5a,b,c;0,0,0'", "was not read"),
])
def test_a_parent_that_cannot_be_checked_is_named_as_such(tag, value, why, tmp_path):
    cand = next(c for c in _candidates((0, 0, 0)))
    phase = sc.magnetic_supercell(_lamno3(), cand, nuclear_group="magnetic").phase
    assert phase.parent_cell is None
    path = _edit(_write(phase, tmp_path / "c.cif"), **{tag: value})
    _, found = _read(path)
    (said,) = [d for d in found if d.code == "CIF_PARENT_NOT_KEPT"]
    assert "not matched" in said.message and why in said.message


# ---------------------------------------------------------------------------
# contradictions and missing parents
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("tag,value", [
    (SYMBOL, "'P m m m'"),               # lacks the glides the child keeps
    (TRANSFORM, "'a,a+b,c;0,0,0'"),      # a cell no setting of Pnma has
])
def test_operations_the_parent_does_not_have_are_refused_where_the_cell_needs_it(
        tag, value, tmp_path):
    """A child whose group has no tabulated type needs its parent (a named child
    reads with a warning instead: the tests below)."""
    phase = _child(*REFUSED_FIVE[1][0]).phase
    assert phase.parent_cell is not None
    path = _edit(_write(phase, tmp_path / "c.cif"), **{tag: value})
    with pytest.raises(ValueError, match="contradict each other") as caught:
        _read(path)
    message = str(caught.value)
    assert str(path) in message and SYMBOL in message and TRANSFORM in message


@pytest.mark.parametrize("origin", ["1/8,0,1/3", "0,1/16,0", "1/7,1/9,1/11"])
def test_a_parent_stated_at_another_origin_is_not_a_contradiction(origin, tmp_path):
    """A symbol does not fix the origin, so a shifted parent still fits, on or
    off the grid of 1/24 that operations are held at."""
    path = _write(_child(*REFUSED_FIVE[1][0]).phase, tmp_path / "c.cif")
    plain, _ = _read(path)
    transform = plain.parent_cell.transform
    assert transform.endswith(";0,0,0")
    moved, _ = _read(_edit(path, **{TRANSFORM: f"'{transform[:-5]}{origin}'"}))
    assert moved.parent_cell.cell == plain.parent_cell.cell

    named = sc.magnetic_supercell(_lamno3(), _candidates((0, 0, 0))[0],
                                  nuclear_group="magnetic").phase
    _, found = _read(_edit(_write(named, tmp_path / "n.cif"),
                           **{TRANSFORM: f"'a,b,c;{origin}'"}))
    (said,) = [d for d in found if d.code == "CIF_PARENT_NOT_KEPT"]
    assert "fit that parent" in said.message


@pytest.mark.parametrize("symbol,q", [
    ("P 3", (2, 1, 0)), ("P -6", (2, 1, 0)), ("P -3", (0, 0, 3)),
    ("P 63/m", (0, 0, 3)), ("R -3 m:H", (0, 0, 3)), ("P -4", (3, 3, 3)),
    ("I a -3 d", (3, 3, 3)), ("P 1 21/n 1", (3, 3, 3)),
])
def test_a_group_is_found_again_after_any_origin_shift(symbol, q):
    """A shift of q/72 or q/48 leaves the operations on the table's grid of 1/24
    and the shift off it, which is where a coarser search gave a false no."""
    group = gemmi.SpaceGroup(symbol)
    unit = Fraction(1, 72 if symbol in ("P 3", "P -6") else 48)
    child = []
    for rot, shift in parent_record._in_parent_cell(
            group, [[Fraction(int(i == j)) for j in range(3)] for i in range(3)], (0, 0, 0)):
        moved = [shift[i] + 24 * unit * (q[i] - sum(rot[i][j] * q[j] for j in range(3)))
                 for i in range(3)]
        assert all(v.denominator == 1 for v in map(Fraction, moved))
        child.append((rot, np.array([int(v) for v in moved], dtype=np.int64)))
    assert parent_record._belongs(child, group, True)
    # the positive arm: one translation off, no origin repairs it
    child.append((child[0][0], np.array([5, 0, 0], dtype=np.int64)))
    assert not parent_record._belongs(child, group, True)


@pytest.mark.parametrize("named", [False, True], ids=["unnamed", "named"])
def test_a_parent_symbol_on_other_axes_is_said_and_never_guessed(named, tmp_path):
    """``P n m a``'s type is right and its axes are not: real files do this.  A
    phase that needs no parent reads and says so; one that does is refused,
    naming the setting to state."""
    phase = (sc.magnetic_supercell(_lamno3(), _candidates((0, 0, 0))[0],
                                   nuclear_group="magnetic").phase
             if named else _child(*REFUSED_FIVE[1][0]).phase)
    path = _edit(_write(phase, tmp_path / "c.cif"), **{SYMBOL: "'P b n m'"})
    if named:
        _, found = _read(path)
        (said,) = [d for d in found if d.code == "CIF_PARENT_NOT_KEPT"]
        message = said.message
    else:
        with pytest.raises(ValueError, match="no tabulated space group") as caught:
            _read(path)
        message = str(caught.value)
    assert "'P b n m' only on the axes of" in message and "'P n m a'" in message


def test_fullprofs_spelling_of_the_parent_tag_is_read(tmp_path):
    """The magCIF reader takes the undefined ``name_H-M``; so does this one."""
    path = _write(_child(*REFUSED_FIVE[1][0]).phase, tmp_path / "c.cif")
    text = path.read_text(encoding="utf-8")
    path.write_text(text.replace(SYMBOL, "_parent_space_group.name_H-M"), encoding="utf-8")
    back, found = _read(path)
    assert back.parent_cell.space_group == "P n m a"
    assert "CIF_MAGNETIC_PARENT_TAG_UNDEFINED" in {d.code for d in found}
    path.write_text(text + "_parent_space_group.name_H-M 'P m m m'\n", encoding="utf-8")
    with pytest.raises(ValueError, match="names two parent space groups"):
        _read(path)


def test_a_cell_its_operations_do_not_allow_is_refused(tmp_path):
    phase = _child(*REFUSED_FIVE[1][0]).phase
    path = _write(phase, tmp_path / "c.cif")
    gamma = phase.cell.gamma.value
    _edit(path, **{"_cell_angle_gamma": f"{gamma + 0.5:.6f}"})
    with pytest.raises(ValueError, match="contradict each other") as caught:
        _read(path)
    assert "gamma" in str(caught.value) and "P n m a" in str(caught.value)


def _printed_beside_su(path, phase):
    """Print the lengths to five decimals with ``(5)`` and the oblique angles to
    one with ``(1)``, as a refinement that fixes the lengths far better than the
    angles does.  Returns each value's printed number and its su."""
    given = {}
    for n in CELL_NAMES:
        value = getattr(phase.cell, n).value
        if n in "abc":
            given[n] = (f"{value:.5f}(5)", float(f"{value:.5f}"), 5e-5)
        elif abs(value - 90.0) > 1e-9:
            given[n] = (f"{value:.1f}(1)", float(f"{value:.1f}"), 0.1)
        else:
            given[n] = ("90.0", 90.0, 0.0)
    _edit(path, **{f"_cell_{'length' if n in 'abc' else 'angle'}_{n}": given[n][0]
                   for n in CELL_NAMES})
    return given


def _row(n):
    """The five Pnma children's index of the child Yue's review built it from."""
    return [case for case, _, _ in REFUSED_FIVE][n]


@pytest.mark.parametrize("index,name", [(0, "b"), (1, "c")], ids=["62su", "7su"])
def test_a_coarse_angle_does_not_pull_a_length_printed_beside_a_small_su(
        index, name, tmp_path):
    """Each printed value counts for its own precision.  Averaging the metric
    with an equal weight on every number moved a length printed to
    ``(5)`` in the fifth decimal by 62 su (``Cm`` in 2a,a+b,c) and by 7 su
    (``Cmc21`` in a,2b,b+c) when the angles were printed to ``(1)`` in the
    first, and said nothing."""
    phase = _child(*_row(index)).phase
    path = _write(phase, tmp_path / "c.cif")
    given = _printed_beside_su(path, phase)
    back, found = _read(path)
    shift = abs(getattr(back.cell, name).value - given[name][1])
    assert shift <= given[name][2], (shift / given[name][2])
    assert not [d for d in found if d.code == "CIF_CELL_TIE_CORRECTED"
                and d.where == [f"phases.0.cell.{name}"]]


@pytest.mark.parametrize("su,own", [
    (True, "its su"), (False, "half a unit of its last printed digit")])
def test_no_value_moves_by_more_than_its_su_without_saying_so(su, own, tmp_path):
    """Whatever the read changes beyond a value's own precision is a warning that
    names the value, the shift and the precision, on every child.  A cell that
    is only rounded moves nothing that far; one value two last digits off its
    symmetry does, where the digits of the others still allow it."""
    said = 0
    for case, _, _ in REFUSED_FIVE:
        phase = _child(*case).phase
        path = _write(phase, tmp_path / "c.cif")
        text = path.read_text(encoding="utf-8")
        for edited in (None, *(n for n in CELL_NAMES
                               if abs(getattr(phase.cell, n).value - 90.0) > 1e-9)):
            path.write_text(text, encoding="utf-8")
            printed, sigma = _print_rounded(path, phase, 3, 2, su)
            if edited is not None:
                i, digits = CELL_NAMES.index(edited), 3 if edited in "abc" else 2
                off = f"{printed[i] + 2 * 10.0 ** -digits:.{digits}f}"
                printed[i] = float(off)
                _edit(path, **{f"_cell_{'length' if edited in 'abc' else 'angle'}_{edited}":
                               off + ("(1)" if su else "")})
            try:
                back, found = _read(path)
            except ValueError as refused:
                assert edited is not None and "contradict each other" in str(refused)
                continue
            for n, was, own_size in zip(CELL_NAMES, printed, sigma, strict=True):
                shift = getattr(back.cell, n).value - was
                hits = [d for d in found if d.code == "CIF_CELL_TIE_CORRECTED"
                        and d.where == [f"phases.0.cell.{n}"]]
                assert bool(hits) == (abs(shift) > own_size), (case, edited, n, shift)
                assert not (hits and edited is None), (case, n)
                for d in hits:
                    said += 1
                    assert f"{abs(shift) / own_size:.1f} times {own}" in d.message
                    assert f"{shift:+.3g}" in d.message
                    assert f"{was} " in d.message or f"{was}°" in d.message
    assert said


@pytest.mark.parametrize("style", ["{:.2f}", "{:.3f}", "{:.4f}(2)"])
@pytest.mark.parametrize("case", FIVE)
def test_lengths_printed_beside_exact_angles_read_back_near_the_planted_cell(
        case, style, tmp_path):
    """rietx prints the angles at full precision, so a cell whose lengths were
    rounded (or given an su) has exact values beside coarse ones, weights many
    orders of magnitude apart.  The read still lands within the rounding."""
    phase = _strained(_child(*case).phase, 0.004)
    path = _write(phase, tmp_path / "r.cif")
    _edit(path, **{f"_cell_length_{n}": style.format(getattr(phase.cell, n).value)
                   for n in "abc"})
    back, _ = _read(path)
    for n in "abc":
        assert abs(getattr(back.cell, n).value - getattr(phase.cell, n).value) < (
            0.006 if style == "{:.2f}" else 0.0006)
    for got, planted in zip(back.parent_cell.strain, phase.parent_cell.strain, strict=True):
        assert got.value == pytest.approx(planted.value, abs=2e-3)


@pytest.mark.parametrize("case", FIVE)
def test_a_length_off_its_symmetry_beside_exact_values_is_refused(case, tmp_path):
    """One length edited by a part in a thousand, everything else exact: no cell
    with the operations' symmetry lies within the printed digits, and the read
    says so, as it did before the cell was weighted."""
    phase = _strained(_child(*case).phase, 0.004)
    path = _write(phase, tmp_path / "x.cif")
    _edit(path, _cell_length_b=repr(phase.cell.b.value * 1.001))
    with pytest.raises(ValueError, match="contradict each other"):
        _read(path)


def test_a_value_printed_without_an_su_is_held_to_half_a_unit_of_its_last_digit(tmp_path):
    """Two decimals and no su: the move to the symmetric cell stays inside the
    digits, so nothing is said, and the cell is the symmetric one to the print."""
    phase = _child(*REFUSED_FIVE[1][0]).phase
    path = _write(phase, tmp_path / "c.cif")
    _edit(path, **{f"_cell_{'length' if n in 'abc' else 'angle'}_{n}":
                   f"{getattr(phase.cell, n).value:.2f}" for n in CELL_NAMES})
    back, found = _read(path)
    assert not [d for d in found if d.code == "CIF_CELL_TIE_CORRECTED"]
    np.testing.assert_allclose(_values(back.cell), _values(phase.cell), atol=0.02)


@pytest.mark.parametrize("dropped", [(SYMBOL,), (TRANSFORM,), (SYMBOL, TRANSFORM)])
def test_with_no_parent_the_refusal_names_what_is_missing(dropped, tmp_path):
    path = _write(_child(*REFUSED_FIVE[0][0]).phase, tmp_path / "c.cif")
    lines = path.read_text(encoding="utf-8").splitlines(keepends=True)
    path.write_text("".join(ln for ln in lines if not ln.startswith(dropped)),
                    encoding="utf-8")
    with pytest.raises(ValueError, match="no tabulated space group") as caught:
        _read(path)
    message = str(caught.value)
    assert "model_dump_json" in message
    assert ("the file states no parent" if len(dropped) == 2 else
            f"no {dropped[0]} is stated") in message


def test_the_five_are_the_groups_the_table_lacks():
    """The read's trigger is the table's silence, the same question
    ``magnetic_supercell`` asks before it writes a ``parent_cell``."""
    for case, _, _ in REFUSED_FIVE:
        phase = _child(*case).phase
        assert _closest_type(tuple(phase.symmetry_operations)) is None


# ---------------------------------------------------------------------------
# a parent the file contradicts, where nothing built needs it
# ---------------------------------------------------------------------------

CONTRADICTED = "CIF_PARENT_CONTRADICTED"
FULLPROF = "_parent_space_group.name_H-M"


def _named_child():
    """A child whose group has a tabulated type, so no parent is needed to read it."""
    phase = sc.magnetic_supercell(_lamno3(), _candidates((0, 0, 0))[0],
                                  nuclear_group="magnetic").phase
    assert phase.parent_cell is None
    return phase


def _without_parent(path):
    lines = path.read_text(encoding="utf-8").splitlines(keepends=True)
    path.write_text("".join(ln for ln in lines if not ln.startswith("_parent")),
                    encoding="utf-8")
    return path


def _said(found, code=CONTRADICTED):
    return [d for d in found if d.code == code]


@pytest.mark.parametrize("tag,value", [
    (SYMBOL, "'P m m m'"),               # lacks the glides the child keeps
    (TRANSFORM, "'a,a+b,c;0,0,0'"),      # a cell no setting of Pnma has
])
def test_a_contradicting_parent_is_dropped_with_a_warning_where_nothing_needs_it(
        tag, value, tmp_path):
    """The child's own group sets its cell and nothing downstream uses the
    parent, so the file reads, as one with no parent items does."""
    path = _edit(_write(_named_child(), tmp_path / "c.cif"), **{tag: value})
    back, found = _read(path)
    (said,) = _said(found)
    assert said.level == "warning" and said.where == ["phases.0.space_group"]
    # the symbol, the transform and the child's group are all quoted, and any of the three may be wrong
    for quoted in (SYMBOL, TRANSFORM, repr(value.strip("'")), repr(back.space_group)):
        assert quoted in said.message, quoted
    assert "of the three" in said.message and "source" in said.suggestion
    assert "unchanged" in said.message
    assert said.suggestion
    assert "CIF_PARENT_NOT_KEPT" not in {d.code for d in found}
    without, silent = _read(_without_parent(path))
    assert back == without and not _said(silent)


def test_a_contradicting_parent_is_still_refused_where_the_cell_needs_it(tmp_path):
    """The positive arm: the same edit on a child whose group is not tabulated."""
    path = _edit(_write(_child(*REFUSED_FIVE[1][0]).phase, tmp_path / "c.cif"),
                 **{SYMBOL: "'P m m m'"})
    with pytest.raises(ValueError, match="contradict each other"):
        _read(path)


def test_two_stated_parents_that_differ_are_dropped_with_a_warning_where_nothing_needs_them(
        tmp_path):
    path = _write(_named_child(), tmp_path / "c.cif")
    path.write_text(path.read_text(encoding="utf-8")
                    + f"{FULLPROF} 'P m m m'\n", encoding="utf-8")
    back, found = _read(path)
    (said,) = _said(found)
    assert "'P n m a'" in said.message and "'P m m m'" in said.message
    assert TRANSFORM in said.message and repr(back.space_group) in said.message
    assert "name different settings" in said.message
    # the operations fit one of the two, and the message says which
    assert (f"fit {SYMBOL} 'P n m a' and do not fit {FULLPROF} 'P m m m'"
            in said.message)
    assert "of the three" not in said.message and "two parent symbols" in said.suggestion
    assert "CIF_PARENT_NOT_KEPT" not in {d.code for d in found}
    assert back == _read(_without_parent(path))[0]


@pytest.mark.parametrize("alt,other,fitting", [
    ("P n m a", "P b n m", 0),       # one group, No. 62, in two settings
    ("P b n m", "P n m a", 1),       # the fitting one under the undefined tag
    ("P m m m", "P b a m", None),    # neither: nothing says which is wrong
])
def test_two_parents_name_settings_and_the_one_the_operations_fit_is_said(
        alt, other, fitting, tmp_path):
    path = _edit(_write(_named_child(), tmp_path / "c.cif"), **{SYMBOL: f"'{alt}'"})
    path.write_text(path.read_text(encoding="utf-8")
                    + f"{FULLPROF} '{other}'\n", encoding="utf-8")
    back, found = _read(path)
    (said,) = _said(found)
    assert "name different settings" in said.message
    assert "different groups" not in said.message
    pair = [f"{SYMBOL} {alt!r}", f"{FULLPROF} {other!r}"]
    if fitting is None:
        assert "nothing here to say which" in said.message
    else:
        assert f"fit {pair[fitting]} and do not fit {pair[1 - fitting]}" in said.message
        assert "nothing here to say which" not in said.message
    assert back == _read(_without_parent(path))[0]


def test_two_stated_parents_that_differ_are_still_refused_where_the_cell_needs_one(
        tmp_path):
    path = _write(_child(*REFUSED_FIVE[1][0]).phase, tmp_path / "c.cif")
    path.write_text(path.read_text(encoding="utf-8")
                    + f"{FULLPROF} 'P m m m'\n", encoding="utf-8")
    with pytest.raises(ValueError, match="names two parent space groups"):
        _read(path)


@pytest.mark.parametrize("needed", [False, True], ids=["tabulated", "not-tabulated"])
def test_one_group_under_two_spellings_is_one_parent(needed, tmp_path):
    """``P n m a`` and ``P 21/n 21/m 21/a`` name one group; gemmi cannot read the
    long symbol, which was taken for a difference.  It is now said to be unread."""
    phase = _child(*REFUSED_FIVE[1][0]).phase if needed else _named_child()
    path = _write(phase, tmp_path / "c.cif")
    plain, _ = _read(path)
    path.write_text(path.read_text(encoding="utf-8")
                    + f"{FULLPROF} 'P 21/n 21/m 21/a'\n", encoding="utf-8")
    back, found = _read(path)
    assert back == plain
    assert not _said(found)
    # gemmi cannot read the long symbol, so it is said to be unread, not different
    (unread,) = _said(found, "CIF_MAGNETIC_PARENT_TAG_UNDEFINED")
    assert "Not read: _parent_space_group.name_H-M 'P 21/n 21/m 21/a'" in unread.message
    assert ("CIF_PARENT_NOT_KEPT" in {d.code for d in found}) is not needed


def test_a_symbol_that_cannot_be_read_is_said_to_be_unread_and_is_no_difference(tmp_path):
    path = _write(_named_child(), tmp_path / "c.cif")
    path.write_text(path.read_text(encoding="utf-8")
                    + f"{FULLPROF} 'P n m q'\n", encoding="utf-8")
    back, found = _read(path)
    assert not _said(found)
    (said,) = _said(found, "CIF_MAGNETIC_PARENT_TAG_UNDEFINED")
    assert said.level == "info"
    assert "Not read: _parent_space_group.name_H-M 'P n m q'" in said.message
    assert "'P n m a'" in said.message
    assert back == _read(_without_parent(path))[0]


def test_an_unreadable_dictionary_symbol_never_gives_way_to_the_other_tag(tmp_path):
    """With ``_alt`` unreadable and the FullProf tag readable and different, the
    reader must not take the FullProf tag's symbol: it names the unread one."""
    from tests.test_magcif import _IONS, _PARENT_ALT, _parent_tags

    path = _parent_tags(tmp_path,
                        "_parent_space_group.name_H-M_alt  'P 42/m 21/n 2/m'\n"
                        f"{FULLPROF}  'P 4/m m m'")
    with pytest.raises(ValueError, match="P 42/m 21/n 2/m"):
        structure_from_cif(str(path), moment_ions=_IONS["Cr2WO6"])
    assert _PARENT_ALT       # the control file states the readable symbol

    nuclear = _write(_named_child(), tmp_path / "c.cif")
    nuclear.write_text(nuclear.read_text(encoding="utf-8").replace(
        "'P n m a'", "'P 2/n 21/m 21/a'") + f"{FULLPROF} 'P m m m'\n", encoding="utf-8")
    back, found = _read(nuclear)
    (said,) = _said(found, "CIF_MAGNETIC_PARENT_TAG_UNDEFINED")
    assert "Not read: _parent_space_group.name_H-M_alt 'P 2/n 21/m 21/a'" in said.message
    assert "'P m m m'" not in said.message.split("Not read:")[1].split(".")[0]
    assert not _said(found) and back == _read(_without_parent(nuclear))[0]


def test_two_unreadable_symbols_are_both_named_as_unread(tmp_path):
    path = _write(_named_child(), tmp_path / "c.cif")
    path.write_text(path.read_text(encoding="utf-8")
                    + f"{FULLPROF} 'P x y z'\n", encoding="utf-8")
    path = _edit(path, **{SYMBOL: "'P n m q'"})
    _, found = _read(path)
    (said,) = _said(found, "CIF_MAGNETIC_PARENT_TAG_UNDEFINED")
    assert "'P n m q'" in said.message and "'P x y z'" in said.message
    assert "Not read:" in said.message and " and _parent_space_group.name_H-M 'P x y z'" in said.message


def test_a_magnetic_file_with_two_differing_parents_is_still_refused(tmp_path):
    """A magCIF builds its model from the parent, so its refusal stays."""
    from tests.test_magcif import _IONS, _PARENT_ALT, _parent_tags

    path = _parent_tags(
        tmp_path, f"{_PARENT_ALT}\n{FULLPROF}  'P 4/m m m'")
    with pytest.raises(ValueError, match="names two parent space groups"):
        structure_from_cif(str(path), moment_ions=_IONS["Cr2WO6"])


def test_the_new_code_has_its_help_and_audit_rows():
    from rietx import _audit
    from rietx import help as rhelp

    assert CONTRADICTED in rhelp.DIAGNOSTIC_HELP
    row = next(r for r in _audit.ROWS if r.name == CONTRADICTED)
    assert row.tier == 1 and row.kind == "code"
