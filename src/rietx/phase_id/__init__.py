"""Phase identification: what a candidate phase would put in a pattern (issue #990).

Slice 1 of the search-match plan posted on #990: :func:`calculated_lines`, a
phase's line list under an instrument, with no pattern and no fit.  It is useful
on its own (a candidate's ticks over a pattern) and is the input every later
slice scores.  Under development, so declared provisional in the manual's
compatibility chapter.
"""

from __future__ import annotations

from .lines import CalculatedLine, CalculatedLines, calculated_lines

__all__ = ["CalculatedLine", "CalculatedLines", "calculated_lines"]
