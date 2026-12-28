- **`PAWLEY_OVERLAP_UNRESOLVED` is gone, and every overlapping group is on the result** (WP-2004).
  A Pawley fit printed one line for each group of overlapping reflections in which a member's esd passed 30 % of its
  value, a limit of rietx's own. `RefinementResult.overlap_groups` now lists every group: its reflections, their
  summed intensity, and the esd of that sum, which only the message held before. A joint fit has the list per pattern,
  on `patterns[h].overlap_groups`, and a series per entry. Code that looks for the code finds nothing, and a
  `levels=` map that names it is refused. `rietx.refine.PAWLEY_UNRESOLVED_REL` no longer judges
  an overlap group.
