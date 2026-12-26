- A series that tries a pattern again no longer keeps an attempt whose last
  stage outgrew its peak windows (`STAGE_WINDOWS_STALE`) over a better one.
  Such an attempt was ranked by the cost of the cut-off peaks, so one could
  win with an Rwp far above the others'.
