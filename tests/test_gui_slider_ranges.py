"""The Interactive tab's typical ranges are help.py's numbers (WP-2378).

`gui/src/lib/interactive.ts:TYPICAL` opens each slider on `rietx.help`'s
`typical` range under a laboratory source. help.py is the one authority for
what a parameter is, so every number in the table must be one help.py states
for that family, and every family must still have an entry. A low end of 0 may
instead be the family's default (the axial terms are off at 0).
"""

import re
from pathlib import Path

from rietx.help import PARAMETER_HELP

TS = Path(__file__).resolve().parents[1] / "gui" / "src" / "lib" / "interactive.ts"


def _table() -> dict[str, tuple[float, float]]:
    text = TS.read_text(encoding="utf-8")
    body = re.search(r"export const TYPICAL[^=]*= \{(.*?)\n\};", text, re.S)
    assert body, "TYPICAL not found in interactive.ts"
    rows = re.findall(r'"([^"]+)": \[(-?[\d.e-]+), (-?[\d.e-]+)\]', body.group(1))
    return {glob: (float(lo), float(hi)) for glob, lo, hi in rows}


def _numbers(text: str) -> set[float]:
    return {abs(float(n)) for n in re.findall(r"\d+(?:\.\d+)?", text.replace("−", "-"))}


def test_every_typical_range_is_help_py_s():
    table = _table()
    assert len(table) == 13
    for glob, (lo, hi) in table.items():
        entry = PARAMETER_HELP[glob]
        stated = _numbers(entry.typical)
        for end in (lo, hi):
            if end == 0 and entry.default is not None and float(entry.default) == 0:
                continue
            assert abs(end) in stated, f"{glob}: {end} is not in help.py's {entry.typical!r}"


def test_the_cell_shift_is_help_py_s():
    text = TS.read_text(encoding="utf-8")
    ppm = float(re.search(r"export const CELL_SHIFT = (\d+)e-6;", text).group(1))
    assert ppm in _numbers(PARAMETER_HELP["phases.*.cell.a"].typical)
