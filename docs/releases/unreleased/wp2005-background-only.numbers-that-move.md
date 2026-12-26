- **A series steps over a frame that fits no better than the background alone** (#1577, WP-2005).
  A blank frame, a beam dump or an empty can now makes the ladder try the frame's remaining starts, a
  staged warm one and a cold one by default. If none beats the background, the frame seeds no
  successor and joins no median, `SeriesEntry.carried` is `False`, and the next pattern starts from
  the last one carried on, as its `seeded_from` records. The frame is not called failed. Until now
  the warm fit was kept and seeded the next pattern. The test is Hamilton's R-factor ratio test
  against the background alone, at the effective number of observations the esds use. It replaces the
  bar of Rwp > 0.8, so a correct fit of sparse data above 0.8 is no longer retried.
