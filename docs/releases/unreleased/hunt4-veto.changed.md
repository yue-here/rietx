- `report(plan=...)` calls a suggestion "already refined" only where the fit refined every parameter
  the suggestion could move. It used to match the plan's patterns alone. So a textured specimen with
  no `preferred_orientation` block was told that its texture was already refined, and a parameter you
  had fixed was too. A suggestion on a parameter you fixed now stays active, and its `rationale`
  names the parameter.
