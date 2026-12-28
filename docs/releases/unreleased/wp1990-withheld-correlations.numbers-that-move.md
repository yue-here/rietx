- A Pawley fit no longer prints a correlation that rounding sets (WP-1990).
  They are read as a Rietveld fit's are, with every direction the data cannot resolve taken out, so `HIGH_CORRELATION` no longer fires on a ρ that rounding sets.
  On brucite, ρ between the Gaussian strain and `lor_size` read −0.61, −0.48 and 0.28 from three starts that differ by about 1 part in 10¹³, and is now `None`. The zero shift against the specimen displacement moves from 0.99857 to 0.99858. No refined value and no esd moves.
- `identifiability.correlation` and `top_correlations` give no ρ for a parameter whose esd is withheld (WP-1990).
  That covers a cell parameter put back after the last solve, a Stephens coefficient whose esd an internal floor sets, and a parameter that lost its esd to a direction the covariance discarded.
  `FLAT_DIRECTION` still names an exact pair. `HIGH_CORRELATION` and `FLAT_DIRECTION` no longer name a parameter of the first two kinds. A pair with a magnetic moment in it is unchanged.
