- `Refinement.suggest` scores an FCJ axial ratio (`instrument.geometry.axial_sl`,
  `axial_hl`) sitting on zero from where a stage freeing it starts, 0.02 for S/L
  and 0.01 for H/L, as it already did surface roughness and a Stephens block. The
  candidate reports `seeded=True` and its `seed_value`. From its exact, nearly zero
  column at zero the gain was 0.63 to 0.81 of what a refit realised on synthetic
  rutile, and the ratio came second to the zero and displacement tie; from the
  start it is 0.75 to 0.98, never above the refit, and on data without axial
  asymmetry it stays under the noise floor (WP-1955, WP-1913).
