# WP-2341 part F, extended to series, joint fits and the GUI (2026-12-22)

- `series_joint.py <standard> series|joint`: each comparison standard cut into two
  interleaved patterns, fitted by its own plan and by the same rows as flags. The plans end
  on a closing stage with wider peak windows, so the two Rwp are not on one set of points.
- `axial_order.py <standard>`: where axial divergence S/L sits among the flag stages.
  `now` is before the sample's widths, `late` after. `axial_order.txt` is its answer.
  `late` cures fluorapatite and worsens fluorite and zincite.
- `axial_lift.txt`: the same script's `now` beside `lift`, where the last stage starts
  an S/L standing at zero from 0.02. `lift` is no worse than `now` on all eight, to 1e-4 in chi-squared, and is what
  ships. `preset` has its closing stage off, so all three columns are on one set of windows.
- `flagstd_shipped.txt`: `../flagstd.py` again on the shipped build, `final` stage included.
- `brucite_lift.py`: brucite by its plan, and by flags with and without the restart of S/L.
- `ramp_flags.py`: the 17-pattern CuCr2O4 ramp by `mccusker_default` and by the same rows as
  flags. 0.03 esd apart at most, the transition between 111 and 123 K on both.
- `gui_together.py`: the GUI's Together beside Staged, from one start.
