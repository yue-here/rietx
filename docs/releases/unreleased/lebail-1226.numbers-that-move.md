- **A Le Bail fit now repeats its plan until Rwp stops falling**, up to 10 times.
  `RefinementPlan.lebail_passes` and `PlanSpec.lebail_passes` defaulted to 1. The
  extraction is fixed inside a solve, so one run of the plan could stop early: on an
  11-BM pattern of CuCr₂O₄ it ended at Rwp 23.3 % with a 70 ppm long, and now ends at
  17.9 % with Pawley's a. Over 26 patterns and five starts, a differed from the best
  Pawley fit's by more than two esds in 28 of 112 fits, where it was 37. A Le Bail fit
  takes about 1.8 times as long. `lebail_passes=1` gives the old answer. A project keeps
  the number it was saved with. So does an `.rxt` file 1.14 wrote:
  with no `passes` line it still means one pass. A file this release writes with no such line means ten.
