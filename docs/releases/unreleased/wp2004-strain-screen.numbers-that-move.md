- **The report's directional-strain reading no longer depends on where its solver stopped** (WP-2004).
  `FitReport.strain` extracted a width per reflection in four Gauss-Newton steps, and overlapped lines had not
  settled by then: on a round-robin brucite pattern `detected` was True at 4 steps and False at 16. It now fits
  three descriptions of the widths to the pattern, each to its minimum: one width, a Stephens block, and a width
  per d-spacing. `StrainAnalysis.r2` is the share of the last one's gain that the Stephens block gets, so its
  value moves on every fit, and `detected` changes on brucite alone among the eight standards of `rietx compare`.
  With a known strain drawn into four measured patterns, the ratio of broadest to narrowest reads within 36 %
  of the planted one. On 48 simulated patterns the planted axis is named in 47, against 28 before, and a wrong
  one in none. On the acridine ones the ratio reads 1.5 to 14 times too large. `StrainAnalysis.settled` is new. It is False where a fit ran
  out of steps, and the row then gives no verdict. The reading is 1.5 to 13 times faster on seven of the
  eight standards, and slower on brucite (1.2 s against 0.4 s, loaded PC).
