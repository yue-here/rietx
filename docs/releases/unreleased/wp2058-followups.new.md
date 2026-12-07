- The `.pcr` reader's `to_structure` takes `cell_limits=False`, as the TOPAS
  reader does, to drop the file's own `Nre` limits on the cell. The `Biso` and
  March `r` limits still apply, and the drop adds no diagnostic.
