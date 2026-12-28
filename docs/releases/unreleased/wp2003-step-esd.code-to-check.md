- **A series step is sized over both patterns' esds** (WP-2003, #1556). `SeriesStep.size_esd` is the step over
  √(σ₁² + σ₂²), as `DirectionGap.gap_esd` is. It was the step over the later pattern's esd alone, which made a step
  between two equally measured patterns read 1.4 times too large. Sizes fall by up to that factor, more where the
  earlier pattern is the worse measured, and the order of `SeriesResult.steps` can change. A step whose earlier pattern
  has no esd now has no size. No fitted value changes.
