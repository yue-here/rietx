- **The report's directional-strain reading no longer depends on where its solver stopped** (WP-2004).
  `FitReport.strain` extracted a width per reflection in four Gauss-Newton steps, and overlapped lines had not
  settled by then: on a round-robin brucite pattern `detected` was True at 4 steps and False at 16. It now fits
  three descriptions of the widths to the pattern, each to its minimum: one width, a Stephens block, and a width
  per d-spacing. `StrainAnalysis.r2` is the share of the last one's gain that the Stephens block gets, so its
  value moves on every fit, and `detected` changes on brucite alone among the eight standards of `rietx compare`.
  With a known strain drawn into four measured patterns, the ratio of broadest to narrowest reads within 36 %
  of the planted one. On 48 simulated patterns the planted axis is named in all, against 28 before. The ratio is
  now quoted only where both widths stand 3 of their esds from zero. That leaves out seven of the eight acridine
  patterns, and the 41 ratios quoted read 0.99 to 1.5 times the planted one. On weaker strain, with the profile
  refined too, a quoted ratio still read up to 5.6 times too large. `StrainAnalysis.narrowest_over_esd` is new, the
  narrowest width over its esd. `StrainAnalysis.settled` is new. It is False where a fit ran
  out of steps, and the row then gives no verdict. The reading is 1.5 to 13 times faster on seven of the
  eight standards, and slower on brucite (1.2 s against 0.4 s, loaded PC).
