- **`Refinement.profile_fraction` refuses a phase whose scale the last fit did not refine** (WP-2073).
  It raises `ValueError` before any refit, naming the scale and how to refine it. With the scale held,
  every refit returned the fraction that value gives, so the range read as a confirmed esd.
  A scale tied to a refined one is still profiled.
