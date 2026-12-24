- **The report matches an unexplained peak to a reflection within 0.85 of the peak's width, and no longer within
  0.08°** (WP-2004). Two lines closer than that show no dip between them (Sparrow 1916). On an 11-BM pattern
  the lines are 0.006° wide, and the fixed window hid 40 % of the foreign lines planted at random. It now
  hides 1 %. `FitReport.unmatched` changes length on most patterns. On the 11-BM NAC fit of
  `examples/nac_11bm.py` it lists 115 observed peaks where it listed 53, and the 62 extra ones sit on the flank of a drawn peak. On a brucite standard it
  lists 18 where it listed 87, and the low-confidence impurity suggestion there is gone. Each entry's window is
  in the new `UnmatchedPeak.match_tol_deg`.
  `match_tol_deg=` still sets a fixed window. A report built without the model still uses 0.08°.
