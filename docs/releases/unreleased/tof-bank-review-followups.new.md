- **A bank builds a phase from its own operation list** (#1548 follow-ups).
  A phase that carries its own `symmetry_operations` (a child cell with a bracketed label) now compiles on a bank from that list, as on a scan, where it used to be refused as an unknown symbol.
  `to_tof_refinement(..., diagnostics=)` adds `TOPAS_TOF_LAW_RANGE` (info) when a law the `.inp` states as an equation was checked over d = 0.25 to 8 Å and the bank's own range leaves it.
