- **`RefinementPlan.closing_window_tol` and `PlanSpec.closing_window_tol` default to `"auto"`, not `None`** (#1850, #1854).
  `"auto"` is settled from the fit's parameter table when a fit starts: 1e-3 where it frees a magnetic width, else `None`.
  Code that tests a plan's default with `is None`, `== None` or its truth value now reads `"auto"`: compare with `"auto"`, or read the plan the fit recorded, which carries the number its closing stage ran at.
  A `project.json`, the plan in a `history.jsonl` header, or a JSON plan written by this version may hold `"auto"`, which 1.14 and earlier refuse; the project format is now 1.8.
