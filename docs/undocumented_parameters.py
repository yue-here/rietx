"""The arguments on the manual's API pages that have no Parameters entry yet.

Shrink-only (WP-2024): `tests/test_reference_pages.py` fails on an argument
missing from both its call's Parameters section and this set, on a line here
whose argument is documented or gone, and on a set whose size is not
`UNDOCUMENTED_CAP`.  Write the entry, delete the line and lower the cap in
the same commit, so the room is not spent on a new argument
(`CONTRIBUTING.md` § A Parameters section under each call).  WP-2025 emptied
the everyday pages' lines, and WP-2026 empties the technique pages'; a line reads
`<name as the page lists it>(<argument>)`, in the pages' reading order.
"""

#: The most lines the set may hold: its size when the gate landed.
UNDOCUMENTED_CAP = 3

UNDOCUMENTED_PARAMETERS = frozenset({
    "rx.help_key_for(path)",
    "rx.RefinementTree(header)",
    "rx.RefinementTree(path)",
})
