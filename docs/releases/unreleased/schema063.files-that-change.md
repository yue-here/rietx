- **1.13.0 refuses the pattern, structure, result, plan and history files this release writes, and this release opens every one 1.13.0 wrote** (#1548).
  Measured on a synthetic LaB₆ fit's files, written by each of 1.13.0 (its tagged source) and this release and read by the other.
  A pattern carries `intensity_basis`, and a result carries `tof` (on each pattern of a joint result too) and a `lorentz_window_tol` on each stage.
  A plan carries `intermediate_lorentz_window_tol` and a `lorentz_window_tol` on each stage, in `project.json` and in a history file's header, and each history node's action carries `lorentz_window_tol`.
  A constant-wavelength fit writes these keys too, most of them as `null`.
  A structure file carries `intensities` and `extracted_intensities` on each phase, as `"structure"` and `null` by default (WP-2321).
  An instrument file is unchanged.
  1.13.0 forbids unknown keys, so it refuses each of them (`docs/contracts/schema.md`, 0.62 → 0.63).
- **A structure file carries `formula_units` on each phase, and a result carries five more keys on each phase quantity and one on its QPA record** (#1598, WP-1340).
  Each phase quantity of a result's `qpa` carries `mole_fraction`, `mole_fraction_stderr`, `mole_fraction_formula_unit`, `mole_fraction_formula_unit_stderr` and `z_source`.
  The record itself carries `formula_unit_withheld`.
  Each is `null` where it is not reported, and `formula_units` is `null` unless declared.
  1.13.0 forbids unknown keys, so it refuses each of them (`docs/contracts/schema.md`, 0.62 → 0.63).
