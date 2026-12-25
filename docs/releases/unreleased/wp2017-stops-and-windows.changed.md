- A stage no longer limits how far the cell of a barely visible phase may move. No fit measured reached that limit, since
  such a cell is held. `CELL_RUNAWAY` still puts back a cell that ran away (WP-2017).
- With `solver="trf"`, a stage no longer stops on the size of the gradient, which depended on the units of the
  intensity. `StageResult.termination` no longer reads `"gtol"` (WP-2017).
