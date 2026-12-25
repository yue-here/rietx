- `Refinement.summary(deliverable="magnetic")` names the magnetic group each magnetic phase
  was fitted in, by its BNS, OG and serial numbers, on one line at the head of the block
  (`phases.0.magnetic_symmetry: BNS 136.499, OG 136.5.1156, serial 1159`), read from the
  structure the fit ended on, with history on or off. A bare integer is read as the serial, so `magnetic_symmetry=136`
  is BNS 21.38, not the 136.499 of a nuclear P4₂/mnm; this line is where that shows. A
  number nothing recorded is said to be absent. A fit with no magnetic group prints what it
  did.
