- **A FullProf or TOPAS file's peak widths are judged where the file has data** (WP-2326).
  `fullprof.to_instrument` and `topas.to_instrument` refused a file whose Gaussian or Lorentzian
  width goes negative anywhere below 2θ = 180°. They now refuse it only inside the range the file
  fits, and a note names the angle otherwise. So a `.pcr` that rietx wrote after a fit to 100°
  reads back. A TOPAS file that states no `start_X` or `finish_X` is judged to 180° as before.
