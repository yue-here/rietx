- **A move in the GUI's History keeps every esd.** Accept, `Make current`, Go back and `⌘Z` dropped
  the esds of the weight fractions, cell volumes, distances and angles, even back to your own fit.
  The files, the report and a script's `live.result()` now have them. They are computed at the
  step's values with no fit (WP-1990). Any that does not reproduce the esds the fit recorded within
  1 % is left out. `rx.replay` still returns no esd.
