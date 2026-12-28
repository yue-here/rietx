- **A data file holding fewer points than its header declares says so.** GSAS, `.uxd` and `.chi`
  files cut short read as whole ones. They still read, with `PATTERN_FEWER_POINTS_THAN_DECLARED` and the number
  of missing points. A cut `.chi` in Q is refused as Q, where it was read as 2θ.
- **A `.uxd` file whose last line of counts is short reads whole.** It lost counts from every line,
  and the rest stood at wrong 2θ: 1003 counts written 8 to a line read as 378.
