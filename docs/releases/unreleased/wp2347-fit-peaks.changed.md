- `fit_peaks` and the GUI's peak editor answer sooner (WP-2347). Processor seconds on one Windows PC,
  before and after: 186 named lines of a dense laboratory pattern 21 to 3.5, 78 lines 4.2 to 1.1, 43
  broad lines 2.8 to 0.5. `pick_peaks` on the first of these went from 7.1 to 2.6, and
  `auto_background` on 132 992 points from 2.1 to 1.6. A group whose fit ran out of steps used to come
  back as `fit_failed`. It now has an answer, so a few such lines become usable, and some lines gain
  `unnamed_neighbour`. Lines that were fitted before keep their positions and intensities. A line
  whose position the data do not fix, beside an empty component, is always flagged `position_unmeasured`. It could
  read as usable at ±75°.
