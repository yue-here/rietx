- **A Rietveld fit that starts with its cell about 2 % off finds it more often** (WP-2317). Since
  1.13.0 every stage but the last computed its peaks over narrower windows, and those cut off the
  widening by which a misplaced cell is found. A stage whose peaks outgrow them and fit no better
  than its start now solves once more from that start, on the 0.3° margin 1.12 used. On one
  synthetic LaB₆ pattern redrawn 100 times, `mccusker_default` reaches the cell 93 times from 2 % off
  and 83 from 2.25 %, where it reached it 81 and 68 times. `StageResult.window_refit_loss` is set on
  such a stage. A fit whose stages do not do this is unchanged to the last bit.
