"""Letters drawn as strokes, from the Hershey simplex font (WP-1470 D8).

The GUI's a, b, c are DOM text over its canvas, and its PNG export draws them
in; a figure without them would be a step back.  A font rasteriser (Pillow,
FreeType) would be a dependency for three letters, so the renderer draws its own
from ``rietx/data/hershey_simplex.json``: vector glyphs, drawn through the same
segment path as the cell frame.  That file carries the acknowledgement its
licence requires; ATTRIBUTION.md names it.

Sizes follow the GUI's letters: an em of 11.5 CSS px (``--text-sm``), scaled
as everything pixel-sized is.  A Hershey capital is 21 units, which is 0.7 em
in a sans-serif, so an em is 30 units; the strokes are a tenth of an em wide,
near the stem of the GUI's weight 600; and a string is centred on its anchor
by the middle of the font's box, −7 to 25 units, as the canvas export centres
with ``textBaseline = "middle"``.
"""

from __future__ import annotations

import json
import math
from functools import cache
from importlib import resources

from ..._about import DATA_PACKAGE

#: Font units in an em: a capital is 21 units and 0.7 em.
EM_UNITS = 30.0
#: The vertical middle of the font's box, −7 to 25 units.
MIDDLE_UNITS = 9.0
#: Half the font's box, −7 to 25 units, about its middle.
HALF_BOX_UNITS = 16.0
#: Stroke width, in ems.
STROKE_EM = 0.1


#: Characters drawn as another: the dashes, quotes and spaces an editor types.
SAME_AS = {**dict.fromkeys("‐‑‒–—−", "-"), **dict.fromkeys("‘’′", "'"),
           **dict.fromkeys("“”″", '"'), "\u00a0": " ", "\u202f": " "}


def _moved(glyph, scale: float, up: float) -> list:
    """A glyph scaled about the baseline and moved ``up``, in font units."""
    advance, lines = glyph
    return [advance * scale, [[v * scale + up * (k % 2) for k, v in enumerate(line)]
                              for line in lines]]


@cache
def _font() -> dict:
    """The file's 95 ASCII characters, and the ones a formula or a temperature
    adds (WP-2419), made of their strokes: digits, + and - as subscripts and
    superscripts, ° as a small ring, and Å as an A under one."""
    text = resources.files(DATA_PACKAGE).joinpath("hershey_simplex.json").read_text(encoding="utf-8")
    font = json.loads(text)["glyphs"]
    for small, up in (("₀₁₂₃₄₅₆₇₈₉₊₋", -5.0), ("⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻", 9.5)):
        font.update({ch: _moved(font[of], 0.62, up)
                     for ch, of in zip(small, "0123456789+-", strict=True)})

    def ring(x, y, r):
        turn = [2.0 * math.pi * k / 12 for k in range(13)]
        return [v for a in turn for v in (x + r * math.cos(a), y + r * math.sin(a))]

    font["°"] = [10.0, [ring(5.0, 18.0, 3.0)]]
    advance, lines = font["A"]
    low = [[v * (0.78 if k % 2 else 1.0) for k, v in enumerate(line)] for line in lines]
    font["Å"] = [advance, [*low, ring(9.0, 19.2, 2.8)]]
    font.update({ch: font[of] for ch, of in SAME_AS.items()})
    return font


def undrawable(text: str) -> str:
    """The characters of ``text`` the font lacks, which :func:`strokes` draws
    as ``?``."""
    return "".join(dict.fromkeys(ch for ch in text if ch not in _font() and ch != "\n"))


def wrapped(text: str, em: float, room: float) -> list[str]:
    """``text`` broken at its spaces into lines at most ``room`` pixels wide."""
    out = []
    for line in text.split("\n"):
        kept = ""
        for word in line.split():
            longer = f"{kept} {word}" if kept else word
            if kept and width(longer, em) > room:
                out.append(kept)
                longer = word
            kept = longer
        out.append(kept)
    return out


def width(text: str, em: float) -> float:
    """The advance of ``text`` at an em of ``em`` pixels."""
    font = _font()
    return sum(font.get(ch, font["?"])[0] for ch in text) * em / EM_UNITS


def strokes(text: str, x: float, y: float, em: float, color) -> list:
    """``text`` centred on image pixel ``(x, y)`` as segments for
    :func:`.raster.draw`: ``((u0, v0, u1, v1), half-width, colour)``, v down."""
    font = _font()
    scale = em / EM_UNITS
    left = x - width(text, em) / 2
    half = 0.5 * STROKE_EM * em
    out = []
    for ch in text:
        advance, lines = font.get(ch, font["?"])
        for line in lines:
            pts = [(left + line[k] * scale, y - (line[k + 1] - MIDDLE_UNITS) * scale)
                   for k in range(0, len(line), 2)]
            out.extend(((p[0], p[1], q[0], q[1]), half, color) for p, q in zip(pts, pts[1:]))
        left += advance * scale
    return out
