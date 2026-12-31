- `Refinement.edit` keeps a restraint on the parameter it was written for when an extra component,
  emission line, background point, peak equation, rigid body or distortion mode before it is
  deleted. The restraint kept its old number before, so it pulled the parameter that took that
  number, and nothing said so. A `prepare` hook in a series has the same fix. A fit that ran after
  such a delete changes.
- Where two extra components hold the same values, `Refinement.edit` refuses to delete one while
  either carries a tie or a restraint. The message says to give one a `label` first. It used to drop
  the ties of both.
- A parameter that an edit removes takes its tie, its restraint and its free setting from the last
  run with it. A correction switched off and on again after a run is left to the plan, where the
  next stage used to refine it. The Python the window exports now does the same.
