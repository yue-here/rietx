- **A Le Bail fit no longer reads its intensities high where the noise reaches the peaks** (#1552). The extraction
  dropped every point below the background, and now it divides the whole observed pattern by the whole calculated one,
  the background in both. On simulated LaB₆ peaks of 2 000 counts over 200 the strong lines read 86 % high before
  and 2 % high now. Measured patterns reach a lower Rwp, by about a tenth at the median of 104 fits to 26 patterns, and a background
  that starts too low is recovered where the fit used to stall. A few starts far from the cell end elsewhere than before.
  The report's Le Bail gap is the ratio to this fit, so it moves too.
- **R_Bragg and R_F are lower on a pattern with few counts** (#1552), and a Fourier map's observed amplitudes move with
  them. At the true model of that LaB₆ pattern R_Bragg read 51 % and now reads 14 %. No refined parameter moves.
