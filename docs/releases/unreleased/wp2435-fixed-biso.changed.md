- A Biso you fixed stays fixed when you switch `Anisotropic ADPs` on for its atom (WP-2435). The new
  tensor was left to the plan, so the next displacement stage refined it. The same holds for a fixed
  tensor switched back to Biso, and for the switch made in Python with `Refinement.edit` or a
  series' `prepare` hook. To refine the new form, set its `vary` to `True` in the same edit, or
  release it afterwards.
