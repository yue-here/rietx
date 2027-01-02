- **A Le Bail fit no longer reads its intensities high where the noise reaches the peaks** (#1552). The extraction
  dropped every point below the background, and now it divides the whole observed pattern by the whole calculated one,
  the background in both. On simulated LaB₆ peaks of 2 000 counts over 200 the strong lines read 86 % high before
  and 2 % high now. Measured patterns reach a lower Rwp, by about a tenth at the median of 104 fits to 26 patterns, and a background
  that starts too low is recovered where the fit used to stall. One known start is lost: 11-BM LaB₆ + cBN with both
  cells 1 % short ended at 13.9 % and now ends at 54 %, with cBN's cell 0.4 % short. Starts from 0.5 % short to 1 % long all
  fit better than before.
  The report's Le Bail gap is the ratio to this fit, so it moves too. At a true model it now reads 1.00 where it read 0.79.
- **A Le Bail fit stored by an older release draws as it was fitted** (#1552). `replay`, and a return to such a step, use the
  intensities the step holds, so the curve has the recorded Rwp to 0.04 % of itself on 18 stored fits. Fitting on from that step, by
  `cherry_pick` or a new stage, extracts by the new rule. `cherry_pick` moved the cell by at most 0.9 esd. Every old file opens.
- **R_Bragg and R_F are lower on a pattern with few counts** (#1552), and a Fourier map's observed amplitudes move with
  them. At the true model of that LaB₆ pattern R_Bragg read 51 % and now reads 14 %. A reflection whose counts sum below zero enters R_F and a map with |F_obs| = 0. No refined parameter moves.
