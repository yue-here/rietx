- **The Python the GUI's Console prints does what the click did** (WP-2378). Some lines did less, or
  something else, so a pasted line or an exported script could end elsewhere than the window.
  Choosing a built-in plan now names the geometry: on a Bragg-Brentano instrument the old line stored
  another plan. A changed geometry, a switch to Pawley and back, and an adopted cell now also print
  the plan that follows. Run plan on a project fitted by Pawley with no stored plan now names Pawley's own.
  A search, a series, an exported file and a stage now print every setting they ran with.
- The exported script now includes edits it used to leave out (WP-2378): limits and restraints, a
  space group, a structure or an instrument read from a file, an adopted cell, and anisotropic
  displacements switched on or off. `Copy` writes a line on a model as the edit it stands for.
- An instrument edit in the GUI no longer records a second, empty step in the history (WP-2378).
