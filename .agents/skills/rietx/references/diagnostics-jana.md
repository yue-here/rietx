# 7k. The Jana reader: what a Jana `.m40` file does not carry

Load it when you read a Jana98/2000 `.m50`/`.m40`/`.m41` set (`rietx.io.projects.jana`, `jana.read_jana`, `jana.to_structure`) and a `Diagnostic` came with it.

*A reference file of the `rietx` skill. The body it belongs to is [`SKILL.md`](../SKILL.md); section numbers are the ones the body cites.*

These are the codes of `rietx.io.projects.jana`. They are §7g's channel and not the engine's: the reader emits them at import into the list you pass in (`jana.read_jana(..., diagnostics=[])`), and none of them ever reaches `result.diagnostics`. §7g, [`references/diagnostics-projects.md`](diagnostics-projects.md), states that rule in full.

| code | what you must not assume, and what to do |
|---|---|
| `JANA_KEYS_MAY_BE_IGNORED` | (warning — `jana.read_jana(..., diagnostics=[])`) The `.m40` keys on the model may not be what Jana refined: automatic mode ignores all but scales and occupancies |
| `JANA_CONSTRAINTS_NOT_CARRIED` | (warning — same) REFINE ties and fixes are not applied (`model.constraints`) |
| `JANA_COORDINATES_SYMMETRY_FIXED`, `JANA_PRINTED_DIGIT_REPAIRED`, `JANA_NOT_CARRIED`, `JANA_SCALE_NOT_COMPARABLE` | (info — same) Fixed-site keys name no free coordinate; named ai and `U^ij` moved onto the allowed form; parts listed are absent, a list that is not complete (`REFINE` commands other than `autkeys` and the constraints are not read; `.m41` sections that change intensities are on the model, applied to nothing); the scale is seeded, not Jana's: refine it first. No Jana key is carried onto `vary`: every parameter is left to the plan. To follow Jana, hold a direction only when no component it moves has a key (`atom.keys`; the cell's on the `.m41` sections); under automatic mode a 0 need not mean held |
