- **After a Le Bail fit, a peak whose top an excluded region hides has no intensity in the reflection table** (WP-2005).
  `ReflectionRow.intensity` and `relative_intensity` are `None`, and the written table leaves the cells empty, where no
  emission line of the reflection has a fitted point within half a peak width of its centre. The number there was noise
  divided by the small share of the peak that was left. One simulated line read 5943 where the whole pattern gives 1067,
  and every relative intensity of the phase was read against it. The history keeps the number, no fit changes, and a
  Pawley fit keeps its number in the table, since it has an esd.
