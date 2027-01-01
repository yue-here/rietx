- **A Le Bail fit no longer reads its intensities high where the noise reaches the peaks** (#1552). The extraction
  dropped every point below the background, and now it divides the whole observed pattern by the whole calculated one,
  the background in both. On simulated LaB₆ peaks of 2 000 counts over 200 the strong lines read 86 % high before
  and 2 % high now. Measured patterns reach a lower Rwp, by about a tenth at the median of 104 fits to 26 patterns, and a background
  that starts too low is recovered where the fit used to stall. One known start is lost: 11-BM LaB₆ + cBN with both
  cells 1 % short ended at 13.9 % and now ends at 54 %, with cBN's cell 0.4 % short. Starts from 0.5 % short to 1 % long all
  fit better than before.
  The report's Le Bail gap is the ratio to this fit, so it moves too. At a true model it now reads 1.00 where it read 0.79.
- **Replaying a Le Bail step fitted by 1.12 to 1.15 draws a better curve than its recorded Rwp says** (#1552). Those
  steps store the stop and no intensity rule, so `replay` and `cherry_pick` extract them by the new rule. On 16 stored fits the drawn Rwp was
  0.2 to 15 % lower, 3 % at the median. The step's recorded values, esds and Rwp are as they were, every old file opens, and a step from
  before 1.12 replays exactly.
- **R_Bragg and R_F are lower on a pattern with few counts** (#1552), and a Fourier map's observed amplitudes move with
  them. At the true model of that LaB₆ pattern R_Bragg read 51 % and now reads 14 %. No refined parameter moves.
