- `report(plan=...)` calls a suggestion "already refined" only where the fit refined every parameter
  the suggestion could move. It used to match the plan's patterns alone, so a suggestion on a
  parameter you had fixed was called already refined. A suggestion on a parameter you fixed now stays active, and its `rationale`
  names the parameter.
