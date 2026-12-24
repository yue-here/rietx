- **Two diagnostic codes about sample widths are gone** (WP-2005, the generality audit's rulings of 2026-11-22).
  Each fired on a threshold of rietx's own, and the number it restated is already on the result, so code that looks for one of them finds nothing. A `levels=` map that names one is refused as an unknown code.
  - `SIZE_UNUSUALLY_SMALL` is gone with `rietx.refine.SIZE_FLAG_SIZE_A` (5 nm). Read the size, in Å, from `result.microstructure[i].term("lor_size").value` and `term("gauss_size")`.
  - `STRAIN_UNUSUALLY_LARGE` is gone with `rietx.refine.STRAIN_FLAG_WIDTH` (1.5 deg). Read the width from `result.microstructure[i].term("lor_strain").coefficient`, and the Δd/d from `.value` beside it; `gauss_strain`'s coefficient is a variance.
