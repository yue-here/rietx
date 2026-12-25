- **`profile_interval` finds both ends for a parameter in a tie with several sources**
  (WP-2018). With three occupancies tied to fill one site and one of them on its floor of 0,
  the side away from the floor stopped on `"error"` with no end. Each refit now starts with the
  other occupancies inside their limits. A side that the tie stops ends there, with the stop
  `"bound"`. `profile_fraction` starts its refits the same way, so a width in such a tie loses
  fewer points to an error. An interval that had both ends keeps them.
