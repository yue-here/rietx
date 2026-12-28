"""A TOPAS phase that leaves out a cell value its space group leaves free (WP-1455).

``to_structure`` has always built an absent edge as ``a`` and an absent angle as
90°.  That is right where symmetry ties or fixes the value.  Elsewhere the number
is not the file's, and the build now says so without changing it.
"""

from __future__ import annotations

import pytest

from rietx.io.projects.topas import read_topas_inp, to_structure

CODE = "TOPAS_CELL_VALUE_MISSING"
NAMES = ("a", "b", "c", "alpha", "beta", "gamma")


def inp(space_group: str, cell: str) -> str:
    return (f'xdd x.xy\n str\n  phase_name "t"\n  {cell}\n'
            f'  space_group "{space_group}"\n  scale @ 0.001\n'
            "  site Al1 x 0.1 y 0.2 z 0.3 occ Al 1 beq 0.5\n")


def _build(tmp_path, space_group: str, cell: str):
    path = tmp_path / "cell.inp"
    path.write_text(inp(space_group, cell), encoding="utf-8")
    found: list = []
    structure = to_structure(read_topas_inp(path), diagnostics=found)
    values = tuple(getattr(structure.phases[0].cell, n).value for n in NAMES)
    return values, [d for d in found if d.code == CODE]


@pytest.mark.parametrize("space_group,cell,values,missing,said", [
    ("P21/c", "a 5.1 b 5.2 c 5.3", (5.1, 5.2, 5.3, 90, 90, 90),
     ["beta"], "states no be, which space group 'P21/c' leaves free. "
               "The cell was built with be = 90°."),
    # the missing angle follows the setting
    ("P 1 1 21/b", "a 5.1 b 5.2 c 5.3", (5.1, 5.2, 5.3, 90, 90, 90),
     ["gamma"], "built with ga = 90°."),
    ("Pmmm", "a 5.1 c 5.3", (5.1, 5.1, 5.3, 90, 90, 90),
     ["b"], "built with b = a = 5.1 Å."),
    ("P4/mmm", "a 5.1", (5.1, 5.1, 5.1, 90, 90, 90), ["c"], "built with c = a = 5.1 Å."),
    ("P-1", "a 5.1 b 5.2 c 5.3", (5.1, 5.2, 5.3, 90, 90, 90),
     ["alpha", "beta", "gamma"], "states no al, be or ga, which"),
    ("P-1", "a 5.1 b 5.2 c 5.3 al 91 ga 92", (5.1, 5.2, 5.3, 91, 90, 92),
     ["beta"], "built with be = 90°."),
])
def test_a_missing_free_value_is_named_and_built_as_before(
        tmp_path, space_group, cell, values, missing, said):
    built, [note] = _build(tmp_path, space_group, cell)
    assert built == values
    assert note.level == "warning"
    assert note.where == [f"phases.0.cell.{n}" for n in missing]
    assert "cell.inp: phase 't' " in note.message and said in note.message
    for name in missing:
        assert f"structure.phases[0].cell.{name}.value = <{name}>" in note.suggestion


@pytest.mark.parametrize("space_group,cell", [
    ("Pm-3m", "a 4.2"), ("Pm-3m", "Cubic(4.2)"), ("P4/mmm", "a 4.2 c 5"),
    ("P63/mmc", "a 5.1 c 9.3 ga 120"), ("Pmmm", "a 5.1 b 5.2 c 5.3"),
    ("P21/c", "a 5.1 b 5.2 c 5.3 be 99"), ("P21/c", "a 5.1 b 5.2 c 5.3 be 90"),
    ("R-3c:R", "a 4.2 al 57 be 57 ga 57"),
    # refused at first use, naming the 120° its group fixes, so no warning here
    ("P63/mmc", "a 5.1 c 9.3")])
def test_a_value_the_space_group_gives_is_silent(tmp_path, space_group, cell):
    assert _build(tmp_path, space_group, cell)[1] == []


def test_the_assignment_sets_the_values_tied_to_the_missing_one(tmp_path):
    """Rhombohedral axes: β and γ follow α, and the table refuses the cell where
    only α is set."""
    _, [note] = _build(tmp_path, "R-3c:R", "a 4.2")
    assert note.where == ["phases.0.cell.alpha"]
    assert note.suggestion.endswith(
        "structure.phases[0].cell.alpha.value = <alpha>; "
        "structure.phases[0].cell.beta.value = <alpha>; "
        "structure.phases[0].cell.gamma.value = <alpha>")
