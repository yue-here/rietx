"""A file's refine flag on a coordinate its site symmetry fixes (WP-2341).

rietx has no direction to refine there, and its table refuses such a flag,
because a caller's request it cannot honour is never dropped in silence.  So a
reader holds the coordinate and says which sites it did that to.  The other
program may have refined one: TOPAS calls a site special to 1e-15 and rietx to
``SITE_TOL``, and FullProf's manual describes no such test.  ``gsas`` and ``gsas2`` read one
flag for x, y and z together and ask before they build; this is for the formats
that flag each coordinate.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from ...schemas import Structure


def hold_fixed_sites(structure: Structure) -> tuple[str, list[str]]:
    """Hold every flagged coordinate of a fully fixed site, in place.

    Returns what a reader's diagnostic says of them, a sentence and its
    ``where``; ``("", [])`` where there is none.
    """
    from ...params.vector import fixed_sites_asking_to_vary

    found = fixed_sites_asking_to_vary(structure)
    for _, site in found:
        for axis in ("x", "y", "z"):
            p = getattr(site, axis)
            if p.vary:
                p.vary = False
                p.vary_from_file = True
    if not found:
        return "", []
    return (f"{len(found)} site(s) carry a refine flag on x, y or z but sit on "
            f"fully fixed special positions "
            f"({', '.join(site.label for _, site in found)}), so their "
            f"coordinates are held.", [f"{base}.x" for base, _ in found])
