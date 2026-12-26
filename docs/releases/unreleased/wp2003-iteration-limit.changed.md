- **A series tries a pattern again when its fit stops at the iteration limit** (WP-2003). The warm
  fit is followed by the whole plan from the same start, then by the whole plan from your starting
  model. Each is run only while the best attempt still reads `max_iter`. The attempt with the lowest
  cost is kept and starts the next pattern. In 1.14 such a pattern was tried again only when its Rwp
  was over 0.8. `SeriesEntry.rungs_tried` lists the attempts, and `reseed=False` switches them off.
