- A fit with `stage_reports=True` now reads its `cancel=` token, or the stop button of `rietx watch`, while it builds
  a stage report. It used to finish the report first, which took minutes on a pattern of 8 000 reflections. The stage
  is kept and its report is dropped. After the last stage `fit` returns its result.
- A cancelled fit with `history=False` keeps the values of the stages that finished. They went back to where the last
  finished stage had started.
