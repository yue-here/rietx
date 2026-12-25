- **A move in the GUI's History keeps the fit's warnings.** After Accept, `Make current`, Go back or
  `⌘Z`, a phase the data cannot see was no longer named with what the fit held of it, and its held
  cell came back in the table as if refined. Pawley intensities set by the restraint were not named
  at all. The findings on the model and on the answer are now read again at the step, with
  `at_bound`, `fit_range` and each fraction's `conditional_on` (WP-1990). `stages` is `None` there
  and was an empty list. `rx.replay` is unchanged.
- `Refinement.run_stage` now gives the findings on the model that `fit` gives, such as
  `DISPERSION_NEGLECTED` and `SPACE_GROUP_SETTING_ASSUMED` (WP-1990).
