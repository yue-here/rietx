- **A joint fit takes time-of-flight banks** (issue #193, T-5).
  `JointRefinement` and `rx.refine_joint` refine several banks of one specimen, and banks beside constant-wavelength scans, as one residual.
  Each bank keeps its own scale, background, calibration (`difc`, `difa`, `tzero`, `difb`) and `profile_tof`; the structure, extinction and sample widths are shared, a size converted between a bank's K/L in Å⁻¹ and a scan's degrees. With a bank listed, the shared size column is K/L in Å⁻¹ whatever the list order.
  Each bank is weighted by its esd column, and a bank with none is refused unless `weights=` states the balance.
  With a cell free, a DIFC needs a pin: a held DIFC, or a phase with a held cell seen in that bank (a standard beside the sample). A set of free DIFCs and free cells that reaches no pin is an exactly flat direction and is refused, naming the DIFCs.
  `PatternResult.tof`, `.axis`, `.axis_unit` and `.x()` carry each bank's flight time.
  Seven codes say what the banks contributed and whether they agree: `BANK_WEIGHT_SHARES`, `BANK_DOMINATES_MISFIT`, `BANK_CELL_INCONSISTENT`, `BANK_SCALE_INCONSISTENT`, `BANK_SIGMA_SUSPECT`, `BANK_REFERENCE_NOT_HIGHEST_ANGLE`, and the opt-in `BANK_LEAVE_ONE_OUT` (`fit(leave_one_out=True)`). `BANK_CELL_INCONSISTENT` is a linearised screen, which a refit with the bank's DIFC free measures.
