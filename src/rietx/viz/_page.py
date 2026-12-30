"""What a figure is when the caller sets nothing: one page width, one type size
and one resolution, read by every figure function (WP-2419).

A figure is built at the size it is read, so these are the size of a report
column or a notebook cell.  Scaling it in the document afterwards divides the
type by the same factor, which is where most unreadable figures come from.  A
journal column is narrower, and takes its own ``figsize=`` and ``font_size=``.
Each function's height follows what it draws.  *(Chosen: WP-2419, 2026-12-24 —
settled by Claude on the maintainer's delegation, "Figures all your call".)*

This module imports nothing, so the structure figure reads it across the
boundary ``tests/test_figure_boundary.py`` pins.
"""

from __future__ import annotations

#: The page's width, in inches.  A figure with a page of its own instead says
#: why in ``tests/test_figure_rules.py``'s ``OWN_PAGE``.
WIDTH = 7.6
#: The size of all the type, in points.
FONT_SIZE = 11.0
#: A saved PNG's pixels per inch, high enough that the type and the reflection
#: marks do not fringe on a high-density screen.
DPI = 300
#: The long side of a picture sized in pixels: the page's width at that density.
PIXELS = round(WIDTH * DPI)


def check_annotate(annotate) -> None:
    """Refuse the likeliest misuse of ``annotate=``: a caption in it."""
    if not isinstance(annotate, bool):
        raise ValueError(f"annotate={annotate!r}: True or False, for the text rietx writes "
                         "about the result; words of your own go in title=")
