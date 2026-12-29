- **A fit with a Le Bail or Pawley phase now has the χ² that `evaluate` gives at its answer** (#2648),
  as a Rietveld fit has. A result is measured on peak windows sized at the values it returns. A
  Pawley fit reported the windows its last stage started from, and a Le Bail fit carried
  intensities partitioned on those. Both now extract the intensities once more at the answer.
  The cell, the widths and every esd stay as they were. On the Pawley fits measured, Rwp moves by up to 0.2 %
  of itself, up or down, and each intensity by under 0.2 esd. The largest moves are on data with
  few channels across a peak. An indexing search's Pawley check has moved further:
  Rwp 0.0474 to 0.0471 on the short scan of tutorial 03b. Under Le Bail χ² falls by 0.85 % on fluorapatite, 0.64 % on a
  simulated 886-reflection pattern and 0.0008 % on SRM 660c.
- `replay`, and a saved project opened again, draw a Le Bail or Pawley step the same way. The stored
  step is unchanged, so the Rwp drawn can differ from the one an earlier release showed: 10.61 % for
  10.81 % at a Le Bail step of a fluorapatite project from 1.14.0.
