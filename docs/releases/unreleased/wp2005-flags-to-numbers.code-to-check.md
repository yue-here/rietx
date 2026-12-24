- **`SIZE_UNUSUALLY_SMALL` is gone** (WP-2005, the generality audit's rulings of 2026-11-22).
  The code fired on a threshold of rietx's own, and the number it restated is already on the result, so code that looks for it finds nothing. A `levels=` map that names it is refused as an unknown code.
  - `SIZE_UNUSUALLY_SMALL` is gone with `rietx.refine.SIZE_FLAG_SIZE_A` (5 nm). Read the size, in Å, from `result.microstructure[i].term("lor_size").value` and `term("gauss_size")`.
