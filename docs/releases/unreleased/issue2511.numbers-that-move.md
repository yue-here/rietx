- **A formula tie now refines a magnetic moment or a background coefficient.**
  With `Refinement.tie(path, expression="a")` on either one, the variable kept
  its starting value and had no esd, and nothing was reported. It now reaches
  the value and the esd that `tie(path, "vars.a")` gives. A fit with such a tie
  should be run again. In a fit that frees an instrument width beside a
  specimen width set by a named variable, the instrument width is now held, as
  it already was when the specimen width was free under its own name
  (`INSTRUMENT_WIDTH_HELD`). A Stephens strain or a texture coefficient set by a
  formula no longer constrains the fit at its starting value; the report still
  flags a negative strain variance or pole density at the answer. (#2511)
