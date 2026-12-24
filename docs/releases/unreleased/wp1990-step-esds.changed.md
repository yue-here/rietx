- **A move in the GUI's History keeps every esd.** Accept, `Make current`, Go back and `⌘Z` dropped
  the esds of the weight fractions, cell volumes, distances and angles, even back to your own fit.
  The files, the report and a script's `live.result()` now have them. They are computed at the
  step's values with no fit (WP-1990). Any that does not reproduce the esds the fit recorded within
  1 % is left out, mostly after a Le Bail fit. The refined CIF, the phase fractions and the result
  can be written at such a step. In Python, `Refinement.checkout` and `rx.replay` still return no esd.
