- The measured peak width behind `PEAK_WIDTH_LAW_MISMATCH` leaves out a picked
  maximum that has no width. Each one used to count as 0°, so a pattern with
  very uneven σ could be told its lines were half as wide as they are.
  `rx.pick_peaks` no longer passes on scipy's warning about such a maximum.
