- **`read_gsas_prm`'s refusal of a non-zero `ZERO` says how to get the file read** (issue #2458, WP-1911).
  The message gives the field's two readings in degrees, a factor of 100 apart, and the steps: set `ZERO` to 0 in the file, then set or refine `instrument.zero_shift`.
  Such a file is still refused, because GSAS itself has not confirmed the unit.
