- **A texture block on an instrument with no stated geometry is refused when the fit is called** (WP-2369).
  `fit`, `run_stage`, `refine_sequential` and `refine_joint` raised it from inside the first stage. The message now starts with the call's name.
