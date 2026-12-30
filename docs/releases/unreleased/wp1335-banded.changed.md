- **A report on a large cell takes about half the time** (WP-1335). A short fit with `stage_reports=True`
  on a simulated pattern of 6 493 reflections took 136-143 s and takes 41-55 s on one
  thread, and 207-235 s and 103 s on 24. A Le Bail fit of 886 reflections takes a sixth to a quarter less. Below about 300 reflections the
  time is the same. Refined values agree with those before to 1.1e-5 of their esd.
