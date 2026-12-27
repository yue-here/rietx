- **`suggest` says how many groups it cut, and a tie's gain does not depend on units**
  (WP-2115, #1392). `SuggestionResult.summary` counts the groups past `top_n`. A tie whose two
  parameters have Jacobian columns 1e11 or more apart in size could be scored as one
  parameter, so its joint gain could read below a member's own. It is now the joint gain.
