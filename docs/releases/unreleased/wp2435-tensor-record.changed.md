- A tensor read from a TOPAS file with `to_structure(..., aniso=True)` no longer leaves a fixed Biso behind when you
  switch it off. The Biso beside it was written with `vary=False`, as if you had fixed it. It is now left to the plan. The
  line an unknown tensor path prints for declaring one is corrected the same way. No fit with the tensor on changes.
