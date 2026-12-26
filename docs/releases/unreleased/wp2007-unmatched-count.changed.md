- **The count of unmatched peaks separates cells at short wavelengths** (WP-2007, #1059).
  `PawleyValidation.unmatched_observed` counts the peaks a candidate cell leaves with no line nearby. Nearby was 0.08° at every wavelength. It is now 0.08° × λ / 1.5405 Å or half a line's width, whichever is larger, and never over 0.08°. On an 11-BM pattern at 0.41 Å the right cell now counts 89 and a cell 0.5 % too large 110, where they read 83 and 82.
  The count grows on Mo, Ag and most synchrotron patterns. At Cu Kα and longer wavelengths it is unchanged. No grade or rank reads it.
