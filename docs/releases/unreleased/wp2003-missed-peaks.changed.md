- **A series tries a pattern again when its fit missed the peaks** (WP-2003). After a cell jump of about 2 %, a warm fit
  often converges with its peaks beside the measured ones and catches a sliver of them. It is now followed by the whole
  plan from the same start, then by the whole plan from your starting model, until one fits. The trigger is that the
  phases explain less than half of what the background alone leaves, and that the previous pattern's model explained
  nothing of this one before the fit. The attempt with the lowest cost is kept and starts the next pattern. In 1.14 any
  fit with an Rwp over 0.8 was tried again. `SeriesEntry.rungs_tried` lists the attempts, and `reseed=False` switches
  them off.
