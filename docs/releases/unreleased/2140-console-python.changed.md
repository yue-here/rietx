- **Every call the GUI's Console prints is valid Python** (WP-2140). An export, a rename or a move on
  Windows printed its path unescaped, so the pasted line was a syntax error. A plan in a call was
  written as prose. It now reads `rx.PlanSpec(stages=[...])`, and `Copy` writes the plan out.
