- **A parameter in a TOPAS equation is never read as a keyword** (WP-1455).
  `occ Ni = q;` with `prm q 0.5` read as 1.0 and now reads as 0.5. The reader took `q` for the site keyword, and `s`, `g`, `co` and any other keyword's name did the same in every slot.
  An equation may now run over several lines. `min` and `max` of a cell edge are evaluated, and belong to the edge they follow. An occupancy with no value no longer takes the number of the next line's `scale` or cell edge.
  `TOPAS_VALUE_UNSETTLED` also names a `weight_percent`, a cell limit or an emission line rietx cannot read, and an occupancy that is a name with no number.
